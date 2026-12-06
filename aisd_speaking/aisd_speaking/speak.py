#!/usr/bin/env python
import io
from gtts import gTTS
from pydub import AudioSegment
from pydub.playback import play
from aisd_msgs.srv import Speak

import rclpy
from rclpy.node import Node


class SpeakService(Node):
    """Offers the 'speak' service: receives text and says it out loud."""

    def __init__(self):
        super().__init__('speak')
        # Register a service named 'speak' of type aisd_msgs/srv/Speak
        self.srv = self.create_service(Speak, 'speak', self.speak_callback)

    def speak_callback(self, request, response):
        # Keep the MP3 in memory instead of writing a temporary file
        with io.BytesIO() as f:
            # Ask Google Text-to-Speech to turn the requested words into English speech (MP3)
            gTTS(text=request.words, lang='en').write_to_fp(f)
            # Rewind the in-memory file to the start so it can be read back
            f.seek(0)
            # Decode the MP3 into an audio segment pydub can play
            song = AudioSegment.from_file(f, format="mp3")
            # gTTS gives 24 kHz audio, but this laptop's sound card only accepts 44.1/48 kHz,
            # so convert it to 48 kHz first (otherwise PyAudio fails: "Invalid sample rate")
            song = song.set_frame_rate(48000)
            # Play it through the speakers (blocks until playback ends)
            play(song)
            # Tell the client the words were spoken
            response.response = "OK"
            return response


def main(args=None):
    # Start ROS 2, create the service node, and wait for requests
    rclpy.init(args=args)
    speak_service = SpeakService()
    rclpy.spin(speak_service)
    speak_service.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
