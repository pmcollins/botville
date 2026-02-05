#!/usr/bin/env python3
"""
Village Economy Simulation v0
A simple economic simulation demonstrating emergent price discovery.
"""

import time
from typing import Optional

from .config import GOODS
from .world import World
from .display import Display, CompactDisplay, VerboseDisplay


def repl(display: Optional[Display] = None):
    world = World()
    current_display: Display = display or CompactDisplay(world.config)
    displays: dict[str, Display] = {"compact": CompactDisplay(world.config), "verbose": VerboseDisplay(world.config)}
    followed_agent: Optional[str] = None

    print("\n" + "═"*50)
    print("VILLAGE ECONOMY SIMULATION v0")
    print("═"*50)
    print("\nAgents:")
    header = "      " + "  ".join(f"{g[:4]:>4}" for g in GOODS)
    print(header)
    for aid in sorted(world.agents.keys()):
        a = world.agents[aid]
        skills = "  ".join(f"{a.get_skill(g):>4.1f}" for g in GOODS)
        print(f"  {aid}   {skills}")
    print(current_display.render_help())

    while True:
        try:
            cmd = input("\n> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not cmd:
            cmd = "s"

        parts = cmd.split()
        action = parts[0]

        if action == "?":
            print(current_display.render_help())
            continue

        if action in ("quit", "q"):
            print("Goodbye!")
            break

        elif action == "s":
            n = 1
            if len(parts) >= 2:
                try:
                    n = int(parts[1])
                except ValueError:
                    print("Invalid number")
                    continue

            for _ in range(n):
                record = world.step()
                print(current_display.render_day(record, world))
                if followed_agent:
                    print(current_display.render_agent_day(record, world, followed_agent))

        elif action == "status":
            print(current_display.render_status(world))

        elif action == "agent":
            if len(parts) < 2:
                print("Usage: agent X")
                continue
            print(current_display.render_agent(world, parts[1].upper()))

        elif action == "history":
            print(current_display.render_history(world))

        elif action == "follow":
            if len(parts) < 2:
                followed_agent = None
                print("Stopped following")
            else:
                agent_id = parts[1].upper()
                if agent_id in world.agents:
                    followed_agent = agent_id
                    print(f"Following agent {agent_id}")
                else:
                    print(f"Unknown agent: {agent_id}")

        elif action == "run":
            interval = 1.0
            days = None
            if len(parts) >= 2:
                try:
                    interval = float(parts[1])
                except ValueError:
                    print("Usage: run [interval] [days]")
                    continue
            if len(parts) >= 3:
                try:
                    days = int(parts[2])
                except ValueError:
                    print("Usage: run [interval] [days]")
                    continue
            print("Running... (Ctrl+C to stop)")
            step = 0
            try:
                while days is None or step < days:
                    record = world.step()
                    print(current_display.render_day(record, world))
                    if followed_agent:
                        print(current_display.render_agent_day(record, world, followed_agent))
                    step += 1
                    if days is not None and step >= days:
                        break
                    time.sleep(interval)
            except KeyboardInterrupt:
                pass
            print(f"\nRan {step} day(s).")

        elif action == "v":
            current_display = displays["verbose"]
            print("Switched to verbose display")

        elif action == "c":
            current_display = displays["compact"]
            print("Switched to compact display")

        else:
            print(f"Unknown command: {cmd}")


if __name__ == "__main__":
    repl()
