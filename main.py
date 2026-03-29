#!/usr/bin/env python3
"""
Facebook Social Media Agent — interactive CLI entry point.

Usage:
    python main.py
    python main.py "Post about our weekend sale starting Friday"
"""
import sys
import atexit
import io

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from facebook_agent.agent import FacebookAgent
from facebook_agent import scheduler


def main():
    # Start the background post scheduler
    scheduler.start_scheduler()
    atexit.register(scheduler.stop_scheduler)

    agent = FacebookAgent()

    # One-shot mode: argument passed directly
    if len(sys.argv) > 1:
        instruction = " ".join(sys.argv[1:])
        print(f"\nInstruction: {instruction}\n")
        reply = agent.run(instruction)
        print(f"\nAgent: {reply}\n")
        return

    # Interactive mode
    print("Facebook Social Media Agent — type 'quit' to exit, 'reset' to start fresh.\n")
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() == "quit":
            break
        if user_input.lower() == "reset":
            agent.reset()
            print("Conversation reset.\n")
            continue

        reply = agent.run(user_input)
        print(f"\nAgent: {reply}\n")


if __name__ == "__main__":
    main()
