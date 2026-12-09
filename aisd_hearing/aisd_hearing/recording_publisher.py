#!/usr/bin/env python
from ament_index_python.packages import get_package_share_directory 
from sys import byteorder
import sys
from array import array
from struct import pack
import os

import pyaudio
import wave
import audioop

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

# Audio configuration - minimum audio amplitude to trigger recording
THRESHOLD = 50
CHUNK_SIZE = 1024
FORMAT = pyaudio.paInt16

class RecordingPublisher(Node):
    def __init__(self):
        # Initialize the ROS 2 node as 'recording_publisher'
        super().__init__('recording_publisher')
        # Publisher that sends recordings on the 'recording' topic
        self.publisher_ = self.create_publisher(String, 'recording', 10)
        # Initially stop listening for audio input
        self.listening = False
        # Call listen() every second
        self.create_timer(1,self.listen) # check once per second

    def listen(self):
        # Do nothing if the loop is running
        if self.listening:
            return
        else:
            self.listening = True
        ##################################
        # TODO (not required for Assignment 3) Change the audio_path to a parameter
        ##################################
        # Location of where the .wav files are saved
        audio_path = get_package_share_directory('aisd_hearing')
        audio_path =  audio_path + "/recordings"
        # Create the recordings folder if it does not exist yet
        os.makedirs(audio_path, exist_ok=True)
        # Default microphone, or the device index given on the command line
        device = find_device(sys.argv)
        # 16000 Hz is the sample rate Whisper works with
        rate = 16000
        while 1:
            # Use the current ROS time as a unique file name
            current_time = str(self.get_clock().now().nanoseconds)
            # Full path of recording
            audio_file = "{}/{}.wav".format(audio_path, current_time)

            try:
                # Record until talking stops, then save to the file
                record_to_file(audio_file, rate=rate, device=device)
            except:
                # Error message if recording fails
                print("Error recording audio. Check your audio device index.")
                sys.exit(1)
        
            # Publish recording path for words_publisher
            msg = String()
            msg.data = audio_file
            self.publisher_.publish(msg)

# True if the loudest sample in this chunk is below THRESHOLD, meaning the chunk is silence
def is_silent(snd_data):
    "Returns True if the sound is below the silent threshold"
    return max(abs(i) for i in snd_data) < THRESHOLD

# Adjust the overall volume so the loudest part reaches MAXIMUM
def normalize(snd_data):
    MAXIMUM = 16384

    if len(snd_data) == 0:
        return snd_data

    peak = max(abs(i) for i in snd_data)

    if peak == 0:
        return snd_data

    times = float(MAXIMUM) / peak

    r = array('h')
    for i in snd_data:
        r.append(max(-32768, min(32767, int(i * times))))

    return r

# Remove the quiet parts at the start and end of the recording
def trim(snd_data):
    "Trim the blank spots at the start and end"
    def _trim(snd_data):
        # Becomes True at the first sample louder than THRESHOLD
        snd_started = False
        r = array('h')

        # Skip samples until sound starts, then keep everything after that point
        for i in snd_data:
            if not snd_started and abs(i)>THRESHOLD:
                snd_started = True
                r.append(i)

            elif snd_started:
                r.append(i)
        return r

    # Trim to the left
    snd_data = _trim(snd_data)

    # Trim to the right (reverse the data, trim the new start, then reverse back)
    snd_data.reverse()
    snd_data = _trim(snd_data)
    snd_data.reverse()
    return snd_data

# Add 'seconds' of silence (zeros) to both ends so playback is not cut off
def add_silence(snd_data, seconds, rate):
    "Add silence to the start and end of 'snd_data' of length 'seconds' (float)"
    r = array('h', [0 for i in range(int(seconds*rate))])
    r.extend(snd_data)
    r.extend([0 for i in range(int(seconds*rate))])
    return r

# Record from the microphone until the speaker stops talking; return the sample width and the samples
def record(rate, device):
    """
    Record a word or words from the microphone and
    return the data as an array of signed shorts.

    Normalizes the audio, trims silence from the
    start and end, and pads with 0.5 seconds of
    blank sound to make sure VLC et al can play
    it without getting chopped off.
    """
    # Open the microphone as a mono, 16-bit input stream
    p = pyaudio.PyAudio()
    stream = p.open(format=FORMAT, channels=1, rate=rate,
        input=True, output=True, frames_per_buffer=CHUNK_SIZE,
        input_device_index=device)

    # num_silent counts silent chunks after speech starts; snd_started is True once speech begins
    num_silent = 0
    snd_started = False

    # Array that collects all the audio samples
    r = array('h')

    while 1:
        # Read one chunk of audio (CHUNK_SIZE samples); little endian, signed short
        snd_data = array('h', stream.read(CHUNK_SIZE, exception_on_overflow=False))
        if byteorder == 'big':
            snd_data.byteswap()
        # Add this chunk to the recording
        r.extend(snd_data)

        # Check whether this chunk is silent
        silent = is_silent(snd_data)

        # After speech has started, count silent chunks; the first loud chunk marks the start of speech
        if silent and snd_started:
            num_silent += 1
        elif not silent:
            if not snd_started:
                print("SPEECH DETECTED - RECORDING STARTED")
        
            snd_started = True
            num_silent = 0

        # Stop once more than 30 silent chunks have been counted since speech started
        if snd_started and num_silent > 30:
            print("RECORDING STOPPED")
            break

    # Close the microphone stream and release PortAudio
    sample_width = p.get_sample_size(FORMAT)
    stream.stop_stream()
    stream.close()
    p.terminate()

    # Clean up: even out the volume, trim the silence, and pad with half a second of silence
    r = normalize(r)
    r = trim(r)
    r = add_silence(r, 0.5, rate)
    return sample_width, r

# Record from the microphone and save a mono, 16-bit, 16 kHz .wav file
def record_to_file(path, rate, device):
    "Records from the microphone and outputs the resulting data to 'path'"
    # Record the audio
    sample_width, data = record(rate, device)

    # Convert to 16 kHz if needed; otherwise pack the samples into raw bytes
    if rate != 16000:
        data_16GHz = audioop.ratecv(data, sample_width, 1, rate, 16000, None)[0]
    else:
        data_16GHz = pack('<' + ('h'*len(data)), *data)
        
    # Write the .wav file: 1 channel, the sample width, 16000 Hz, then the audio data
    wf = wave.open(path, 'wb')
    wf.setnchannels(1)
    wf.setsampwidth(sample_width)
    wf.setframerate(16000)
    wf.writeframes(data_16GHz)
    wf.close()



def find_device(args):
    p = pyaudio.PyAudio()
    info = p.get_host_api_info_by_index(0)
    numdevices = info.get('deviceCount')
    
    device = -1
    
    if len(args) > 1 and args[1] != "--ros-args":
        if args[1] == "-1":
            print("\nListing audio devices and exiting: ")
            # Print audio devices
            # Ref: https://stackoverflow.com/a/39677871
            for i in range(0, numdevices):
                if (p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels')) > 0:
                    print("Input Device id ", i, " - ", p.get_device_info_by_host_api_device_index(0, i).get('name'))
            sys.exit(0)
        else:
            try:
                device = int(args[1])
            except ValueError:
                print("Invalid audio device id.")
                print("usage: ros2 run aisd_hearing recording_publisher [audio_device_index]")
                sys.exit(1)
    elif len(args) == 1 or (len(args) > 1 and args[1] == "--ros-args"): # search for default device        
        for i in range(0, numdevices):
             if (p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels')) > 0:
                 if p.get_device_info_by_host_api_device_index(0, i).get('name') == 'default':
                     device = i
                     print("Using device {}".format(i))
                     break
        if device == -1:
            print("Unable to find default device. Here are the available audio devices: ")
            for i in range(0, numdevices):
                if (p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels')) > 0:
                    print("Input Device id ", i, " - ", p.get_device_info_by_host_api_device_index(0, i).get('name'))
            sys.exit(1)
    else:
        print("usage: ros2 run aisd_hearing recording_publisher [audio_device_index]")
        sys.exit(1)

    return device
        
# Main function
def main(args=None):
    # Initialize ROS 2 communications
    rclpy.init(args=args)
    # Create instance of a RecordingPublisher node
    recording_publisher = RecordingPublisher()
    # Keep the node running and listening for incoming service requests until interrupted
    rclpy.spin(recording_publisher)
    recording_publisher.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()
