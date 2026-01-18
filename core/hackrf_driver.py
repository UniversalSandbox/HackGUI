import logging
import time
import subprocess
import numpy as np

logger = logging.getLogger(__name__)

class HackRFDevice:
    def __init__(self):
        self._is_open = False
        self._process = None # Subprocess for hackrf_transfer
        self._serial_number = None
        self._board_id = None
        self._firmware_ver = None
        
        # State
        self._frequency = 100e6
        self._sample_rate = 2e6 
        self._lna_gain = 32
        self._vga_gain = 32
        self._amp_enable = False
        self._antenna_enable = False
        self.last_error = None

    def check_device(self):
        """
        Check for connected device via hackrf_info.
        Returns dict with info or None.
        """
        try:
            result = subprocess.run(['hackrf_info'], capture_output=True, text=True, timeout=2)
            if result.returncode == 0 and "Found HackRF" in result.stdout:
                info = {}
                for line in result.stdout.split('\n'):
                    if "Serial number" in line:
                        info['serial'] = line.split(':')[-1].strip()
                    if "Board ID Number" in line:
                        info['board'] = line.split(':')[-1].strip()
                    if "Firmware Version" in line:
                        info['firmware'] = line.split(':')[-1].strip()
                return info
            return None
        except Exception as e:
            logger.error(f"Error checking device: {e}")
            return None

    def open(self):
        """
        In this subprocess architecture, "open" means we verify existence.
        We don't hold a handle until we start streaming.
        """
        info = self.check_device()
        if info:
            self._serial_number = info.get('serial')
            self._board_id = info.get('board')
            self._firmware_ver = info.get('firmware')
            self._is_open = True
            logger.info(f"HackRF Detected: {self._serial_number}")
            return True
        else:
            logger.error("No HackRF Device found via hackrf_info.")
            return False

    def close(self):
        self.stop_stream()
        self._is_open = False

    def is_open(self):
        return self._is_open

    def start_rx_stream(self):
        """
        Start hackrf_transfer in receive mode piping to stdout.
        """
        if self._process:
            return # Already running

        cmd = [
            'hackrf_transfer',
            '-r', '-', # Receive to stdout
            '-f', str(int(self._frequency)),
            '-s', str(int(self._sample_rate)),
            '-l', str(int(self._lna_gain)),
            '-g', str(int(self._vga_gain)),
            '-a', '1' if self._amp_enable else '0',
            '-p', '1' if self._antenna_enable else '0'
        ]
        
        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE  # Capture stderr for debug
            )
            logger.info(f"Started RX Stream: {' '.join(cmd)}")
            
            # fast fail check
            time.sleep(0.1)
            if self._process.poll() is not None:
                err = self._process.stderr.read().decode('utf-8')
                logger.error(f"HackRF failed to start immediately: {err}")
                print(f"HackRF Start Error: {err}")
                self.last_error = err
                self._process = None
            else:
                self.last_error = None
                
        except Exception as e:
            logger.error(f"Failed to start RX stream: {e}")
            self.last_error = str(e)

    def stop_stream(self):
        if self._process:
            self._process.terminate()
            self._process = None

    def read_samples(self, num_samples=1024):
        """
        Read IQ samples from the running process stdout.
        Format is signed 8-bit IQ (Interleaved).
        Returns numpy array of complex64 (normalized -1 to 1).
        """
        if not self._process:
            self.start_rx_stream()
            if not self._process:
                return np.array([], dtype=np.complex64)
        
        # Check if process is still alive
        if self._process.poll() is not None:
             # Process died
            logger.error(f"HackRF Process died unexpectedly. Return code: {self._process.returncode}")
            
            # Read stderr to find out why
            try:
                stderr_output = self._process.stderr.read().decode('utf-8')
                if stderr_output:
                    logger.error(f"HackRF Stderr: {stderr_output}")
                    print(f"HackRF Error: {stderr_output}") # Print to console for user visibility
            except Exception as e:
                logger.error(f"Could not read stderr: {e}")

            self._process = None
            return np.array([], dtype=np.complex64)

        # 8-bit IQ means 2 bytes per complex sample
        bytes_to_read = num_samples * 2
        
        try:
            raw_data = self._process.stdout.read(bytes_to_read)
            if not raw_data or len(raw_data) < bytes_to_read:
                return np.array([], dtype=np.complex64)

            # Convert 8-bit signed int to complex
            # Data is I, Q, I, Q ... signed 8 bit (-128 to 127)
            # Create view
            int_data = np.frombuffer(raw_data, dtype=np.int8).astype(np.float32)
            
            # Normalize to -1.0 to 1.0
            int_data /= 128.0
            
            # Form complex numbers
            # I is even indices, Q is odd
            i_samples = int_data[0::2]
            q_samples = int_data[1::2]
            
            complex_data = i_samples + 1j * q_samples
            return complex_data
            
        except Exception as e:
            logger.error(f"Error reading stream: {e}")
            return np.array([], dtype=np.complex64)

    def set_frequency(self, freq_hz):
        self._frequency = freq_hz
        # If streaming, we might need to restart stream or supports interactive mode?
        # hackrf_transfer does NOT support interactive changes via stdin usually.
        # We must restart the process.
        if self._process:
            self.stop_stream()
            self.start_rx_stream()

    def set_sample_rate(self, rate):
        self._sample_rate = rate
        if self._process:
            self.stop_stream()
            self.start_rx_stream()

    def set_lna_gain(self, gain):
        self._lna_gain = gain
        if self._process:
            self.stop_stream()
            self.start_rx_stream()

    def set_vga_gain(self, gain):
        self._vga_gain = gain
        if self._process:
            self.stop_stream()
            self.start_rx_stream()

    def set_amp_enable(self, enable):
        self._amp_enable = enable
        if self._process:
            self.stop_stream()
            self.start_rx_stream()

    def set_antenna_enable(self, enable):
        self._antenna_enable = enable
        if self._process:
            self.stop_stream()
            self.start_rx_stream()
            
    # Mock data references removal
    def get_serial_number(self):
        return self._serial_number if self._serial_number else "Unknown"

    def get_firmware_version(self):
        return self._firmware_ver if self._firmware_ver else "Unknown"

    def get_board_id(self):
        return self._board_id if self._board_id else "Unknown"
