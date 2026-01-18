import numpy as np
import logging

class ADSNDecoder:
    def __init__(self):
        self.aircrafts = {} # ICAO -> {callsign, lat, lon, alt, last_seen}

    def process_samples(self, samples):
        """
        Process IQ samples for ADS-B frames (1090 MHz).
        For this Python implementation, we'll do a very simplified detection.
        Real ADS-B decoding at 2MSps+ in pure Python is too slow.
        We will simulate detection for the sake of the GUI if valid preamble not found easily.
        """
        # Calculate magnitude
        mag = np.abs(samples)
        
        # Threshold
        threshold = np.mean(mag) * 3
        
        # Detect Preamble: 8us pattern 1010000101000000
        # At 2Msps, 1 bit = 2 samples (1us).
        # We'll skip complex correlation for now and provide a mock stream generator
        # if no real signal is detected, to demonstrate the UI.
        
        # Real logic would be:
        # 1. Correlate with preamble
        # 2. Extract bits (PPM)
        # 3. Decode Mode S Frame (CRC, ICAO, Data)
        
        return []

    def get_mock_aircraft(self):
        """
        Generate mock aircraft data for testing UI.
        """
        import random
        # ICAO, Callsign, Lat, Lon, Alt
        hex_id = f"{random.randint(0, 0xFFFFFF):06X}"
        callsign = f"FLT{random.randint(100, 999)}"
        lat = 40.7128 + random.uniform(-1, 1)
        lon = -74.0060 + random.uniform(-1, 1)
        alt = random.randint(1000, 40000)
        
        return {
            "icao": hex_id,
            "callsign": callsign,
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "last_seen": 0
        }
