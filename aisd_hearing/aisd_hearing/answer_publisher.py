#!/usr/bin/env python
# AnswerPublisher (bonus): instead of echoing, ask a local Ollama model for an answer.
#   subscribes to: words  (std_msgs/String) - the text Whisper heard
#   publishes to:  answer (std_msgs/String) - the model's reply
# Run speak_client with "--ros-args -r words:=answer" so the reply is spoken.

import json
import threading
import urllib.request

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class AnswerPublisher(Node):
    def __init__(self):
        super().__init__('answer_publisher')
        # ROS 2 parameters, so the model and server can be changed from the command line:
        #   ros2 run aisd_hearing answer_publisher --ros-args -p model:=qwen2.5:1.5b
        self.declare_parameter('model', 'qwen2.5:0.5b')
        self.declare_parameter('ollama_url', 'http://localhost:11434/api/generate')
        self.model = self.get_parameter('model').value
        self.url = self.get_parameter('ollama_url').value

        # Publisher for the model's reply
        self.publisher_ = self.create_publisher(String, 'answer', 10)
        # Subscriber for the words Whisper heard
        self.subscription = self.create_subscription(
            String, 'words', self.listener_callback, 10)

        # True while we are waiting for Ollama. New words that arrive during
        # that time are dropped, so answers never pile up behind a slow model.
        self.busy = False
        self.get_logger().info('Using Ollama model "%s"' % self.model)

    def listener_callback(self, msg):
        question = msg.data.strip()
        if question == '':
            return
        if self.busy:
            self.get_logger().info('Still thinking, ignoring: "%s"' % question)
            return
        self.busy = True
        self.get_logger().info('Question: "%s"' % question)
        # Ask the model in a separate thread so this callback returns at once
        # and the node keeps spinning while the model is working.
        threading.Thread(target=self.ask_ollama, args=(question,), daemon=True).start()

    def ask_ollama(self, question):
        try:
            # Body of the Ollama /api/generate request.
            # "system" tells the model to keep it short, because the reply is spoken aloud.
            # "stream": False means we get the whole reply in one JSON object.
            body = json.dumps({
                'model': self.model,
                'system': 'You are a friendly robot. Answer in one or two short English sentences.',
                'prompt': question,
                'stream': False,
            }).encode('utf-8')
            request = urllib.request.Request(
                self.url, data=body, headers={'Content-Type': 'application/json'})
            # Send the POST request and wait (up to 60 s) for the reply
            with urllib.request.urlopen(request, timeout=60) as reply:
                result = json.loads(reply.read().decode('utf-8'))
            # The generated text is in the "response" field
            answer = String()
            answer.data = result['response'].strip()
            self.get_logger().info('Answer: "%s"' % answer.data)
            self.publisher_.publish(answer)
        except Exception as e:
            # For example Ollama is not running ("ollama serve") or the model is not pulled
            self.get_logger().error('Ollama request failed: %s' % e)
        finally:
            # Ready for the next question
            self.busy = False


def main(args=None):
    rclpy.init(args=args)
    answer_publisher = AnswerPublisher()
    rclpy.spin(answer_publisher)
    answer_publisher.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
