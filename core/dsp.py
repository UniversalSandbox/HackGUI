import numpy as np
from scipy import signal

def calculate_fft(samples, sample_rate, fft_size=1024):
    """
    Calculate the FFT of the given complex samples.
    Returns (freqs, magnitude_db).
    """
    # Apply window function (Hanning is good for general purpose)
    window = np.hanning(len(samples))
    windowed_samples = samples * window

    # Calculate FFT
    fft_result = np.fft.fftshift(np.fft.fft(windowed_samples, n=fft_size))
    
    # Calculate Magnitude in dB
    # Add small epsilon to avoid log(0)
    magnitude = 20 * np.log10(np.abs(fft_result) + 1e-12)
    
    # Calculate Frequency Bins
    freqs = np.fft.fftshift(np.fft.fftfreq(fft_size, d=1/sample_rate))
    
    return freqs, magnitude

def create_waterfall_line(magnitude_db, min_level=-100, max_level=0):
    """
    Convert magnitude dB data into a color-mapped row for the waterfall.
    returns normalized values 0-1 or 0-255 map.
    """
    # Clip values to range
    line = np.clip(magnitude_db, min_level, max_level)
    # Normalize to 0-1
    line = (line - min_level) / (max_level - min_level)
    return line

def demodulate_fm(samples):
    """
    Demodulate FM signal (WBFM/NBFM).
    Returns real audio samples.
    """
    # Calculate phase difference between consecutive samples
    # y[n] = angle(x[n] * conj(x[n-1]))
    # This approximates the instantaneous frequency
    if len(samples) < 2:
        return np.array([], dtype=np.float32)
        
    x = samples[1:] * np.conj(samples[:-1])
    demodulated = np.angle(x)
    return demodulated.astype(np.float32)

def demodulate_am(samples):
    """
    Demodulate AM signal.
    Returns real audio samples.
    """
    # AM is simply the magnitude of the complex signal
    demodulated = np.abs(samples)
    # Remove DC component (optional, but good for audio)
    demodulated = demodulated - np.mean(demodulated)
    return demodulated.astype(np.float32)

def simple_resample(samples, in_rate, out_rate):
    """
    Decimate using scipy.signal.decimate for better anti-aliasing.
    """
    if in_rate <= out_rate:
        return samples
    
    decimation_factor = int(in_rate / out_rate)
    if decimation_factor < 1: 
        return samples
    
    # Using 'fir' allows pure python fallback if needed, but 'iir' is faster
    # But scipy decimate is relatively fast.
    try:
        # We process small chunks, so zero-phase filter might have boundary effects
        # but it's better than naive slicing.
        # However, for real-time streaming, strict decimate might glitch at boundaries.
        # A simple boxcar averaging (mean) is faster and better than slicing.
        
        # Reshape to (new_len, factor) and mean
        new_len = len(samples) // decimation_factor
        if new_len == 0:
            return np.array([], dtype=samples.dtype)
            
        truncated_len = new_len * decimation_factor
        reshaped = samples[:truncated_len].reshape(new_len, decimation_factor)
        return np.mean(reshaped, axis=1).astype(samples.dtype)

    except Exception as e:
        print(f"Resample error: {e}")
        return samples[::decimation_factor]

def detect_mode_s_preamble(magnitude):
    """
    Detect Mode S Preamble (8us pattern).
    Pattern: Pulse(0.5us) - Gap(0.5us) - Pulse(0.5us) - Gap(0.5us) ...
    Positions: 0, 1.0, 3.5, 4.5 us
    At 2 MSps, 1us = 2 samples.
    Pulses at indices: 0, 2, 7, 9
    """
    # Simple correlation kernel
    # [1, 0, 1, 0, 0, 0, 0, 1, 0, 1] -> roughly
    # We look for High at 0, 2, 7, 9 and Low at 1, 3, 4, 5, 6, 8
    
    if len(magnitude) < 16:
        return []

    # Thresholding
    threshold = np.mean(magnitude) * 3.0
    
    # Scan
    # This is slow in pure python loops. Vectorized approach needed.
    # But for illustration/proto:
    
    # Create a correlation kernel
    kernel = np.array([1, -1, 1, -1, -1, -1, -1, 1, -1, 1], dtype=np.float32)
    # This kernel expects: High, Low, High, Low, Low, Low, Low, High, Low, High
    
    # Correlate
    correlation = signal.correlate(magnitude, kernel, mode='valid')
    
    # Find peaks above threshold
    # More sensitive: use a combination of absolute threshold and relative max
    # np.max(correlation) * 0.7 is too restrictive if one signal is very strong.
    # We use a threshold based on the average noise level or a lower relative max.
    noise_floor = np.mean(correlation)
    min_threshold = noise_floor + (np.max(correlation) - noise_floor) * 0.4
    
    peaks = np.where(correlation > min_threshold)[0]
    
    return peaks

def decode_mode_s(magnitude, peaks):
    """
    Attempt to decode Mode S frames from magnitude data at given peak locations.
    Assumes 2MSps sample rate.
    Returns list of {'icao': str, 'hex_str': str}
    """
    messages = []
    
    # 1 bit = 1us = 2 samples at 2MSps
    # Frame: Preamble (8us/16samples) + Data (112 bits * 2 = 224 samples)
    # Total msg len ~ 240 samples
    
    for start_idx in peaks:
        # Check alignment
        # The peak is usually the first pulse of preamble at 0.0us.
        # Data starts at 8.0us = 16 samples later.
        data_start = start_idx + 16
        
        if data_start + 224 > len(magnitude):
            continue
            
        # Extract bits
        bits = []
        # ADS-B is 112 bits (Extended Squitter)
        # But we also have 56 bit messages. We'll try to read 112.
        
        # Manchester / PPM:
        # 1: High, Low
        # 0: Low, High
        # 2 samples per bit.
        
        confidence = 0
        valid = True
        
        for i in range(112): # 112 bits max
            s0 = magnitude[data_start + i*2]
            s1 = magnitude[data_start + i*2 + 1]
            
            if s0 > s1:
                bits.append(1)
            elif s1 > s0:
                bits.append(0)
            else:
                # signal too weak or equal?
                valid = False
                break
                
        if not valid:
            continue
            
        # Basic Parsing
        # Downlink Format (DF) is first 5 bits
        df_val = 0
        for b in bits[:5]:
            df_val = (df_val << 1) | b
            
        # We generally care about DF17 (ADS-B) or DF11 (All Call)
        # DF17 = 10001 (17)
        if df_val == 17:
             # Extended Squitter (112 bits)
             # ICAO Address is bits 9 to 32 (24 bits)
             # Index 8 to 31
             icao_int = 0
             for b in bits[8:32]:
                 icao_int = (icao_int << 1) | b
             
             icao_hex = f"{icao_int:06X}"
             
             # Extract Data Payload (bits 33 to 88 -> 56 bits)
             # Index 32 to 88
             msg_bits = bits[32:88]
             
             # Type Code (First 5 bits of payload)
             tc = 0
             for b in msg_bits[:5]:
                 tc = (tc << 1) | b
                 
             messages.append({
                 "icao": icao_hex, 
                 "df": 17,
                 "tc": tc,
                 "payload": msg_bits
             })
             
    return messages
