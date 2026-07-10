# Pomodoro CLI

A terminal-based Pomodoro timer written in Python with real-time countdown display, interactive commands, and system notifications.

## Features

- **Customizable timing** — study duration, break duration, and repeat count
- **Real-time countdown** — per-second updates on the same lines (no scrolling)
- **Color-coded phases** — Studying (cyan), Resting (green), Paused/Stopped (yellow)
- **Interactive commands** — control the timer without leaving the terminal
- **System notifications** — alerts on macOS, Windows, and Linux at phase transitions
- **Zero dependencies** — uses only Python standard library (optional `win10toast` on Windows)
- **Internationalization** — auto-detects system language (Chinese / English)

## Requirements

- Python 3.11+

### Optional

- Windows: `win10toast` for toast notifications (`pip install win10toast`)

## Quick Start

```bash
# Default settings: 1h study, 10min break, unlimited repeats
python pomodoro.py

# Classic Pomodoro: 25min study, 5min break, 4 repeats
python pomodoro.py -s 00:25:00 -b 00:05:00 -r 4

# Quick test: 5s study, 3s break, 2 repeats
python pomodoro.py -s 00:00:05 -b 00:00:03 -r 2
```

## Usage

```
python pomodoro.py [-s STUDY] [-b BREAK] [-r REPEAT]

Options:
  -s, --study   Study duration (hh:mm:ss), default 01:00:00
  -b, --break   Break duration (hh:mm:ss), default 00:10:00
  -r, --repeat  Number of repeats, -1 for unlimited (default)
```

## Runtime Commands

Type these commands while the timer is running:

| Key | Action |
|-----|--------|
| `p` | Pause the current phase |
| `r` | Resume after pause / restart after stop |
| `s` | Stop current phase, reset to study (waits for `r`) |
| `d` | Exit the program immediately |
| `Ctrl+C` | Graceful exit |

Your keystrokes appear in the command hint area at the bottom of the display.

## Display

```
Studied 2 times  |  Rested 1 time
Studying  00:18:35
p:Pause s:Stop r:Resume d:Quit
```

- **Line 1** — completed study and break counts
- **Line 2** — current phase and countdown
- **Line 3** — available commands (typed input appears after `>`)

All three lines update in place without scrolling.

## Project Structure

```
pomodoro/
├── README.md
├── pomodoro.py
└── requirements.txt
```
