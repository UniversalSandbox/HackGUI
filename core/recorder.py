import numpy as np
import os
import time

class IQRecorder:
    def __init__(self, output_dir="recordings"):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
        self.current_file = None
        self.is_recording = False

    def start_recording(self, filename=None):
        if filename is None:
            filename = f"recording_{int(time.time())}.iq"
        
        path = os.path.join(self.output_dir, filename)
        try:
            self.current_file = open(path, "wb")
            self.is_recording = True
            return True
        except Exception as e:
            print(f"Error starting recording: {e}")
            return False

    def write_samples(self, samples):
        if self.is_recording and self.current_file:
            # Save as complex64 binary
            try:
                self.current_file.write(samples.tobytes())
            except Exception as e:
                print(f"Error writing samples: {e}")

    def stop_recording(self):
        if self.is_recording and self.current_file:
            self.current_file.close()
            self.current_file = None
            self.is_recording = False

    def load_samples(self, filepath, count=-1):
        """
        Load samples from a file.
        count: number of samples to load, -1 for all.
        """
        try:
            samples = np.fromfile(filepath, dtype=np.complex64, count=count)
            return samples
        except Exception as e:
            print(f"Error loading samples: {e}")
            return np.array([], dtype=np.complex64)
