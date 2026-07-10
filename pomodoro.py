#!/usr/bin/env python3
"""Terminal Pomodoro Timer"""

import argparse
import locale
import os
import platform
import signal
import subprocess
import sys
import termios
import threading
import time


# ============================================================
# 国际化
# ============================================================
def _detect_lang():
    for env in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(env, "")
        if val:
            lang = val.split(".")[0].split("_")[0].lower()
            if lang in ("zh", "en"):
                return lang
    try:
        loc = locale.getdefaultlocale()
        if loc and loc[0]:
            lang = loc[0].split("_")[0].lower()
            return lang if lang in ("zh", "en") else "en"
    except Exception:
        pass
    return "en"


LANG = _detect_lang()

_T = {
    "err_format":             {"zh": "格式必须为 hh:mm:ss，实际: '{}'", "en": "Format must be hh:mm:ss, got: '{}'"},
    "err_parse":              {"zh": "无法解析时间: '{}'", "en": "Cannot parse time: '{}'"},
    "err_negative":           {"zh": "时间不能为负数", "en": "Duration cannot be negative"},
    "err_range":              {"zh": "分钟和秒必须在 0-59 之间", "en": "Minutes and seconds must be in 0-59"},
    "err_zero":               {"zh": "时长必须大于 0", "en": "Duration must be greater than 0"},
    "err_repeat":             {"zh": "重复次数必须 >= 1 或 = -1（无限制）", "en": "Repeat count must be >= 1 or = -1 (unlimited)"},
    "studied":                {"zh": "已学习 {} 次", "en": "Studied {} times"},
    "rested":                 {"zh": "已休息 {} 次", "en": "Rested {} times"},
    "phase_study":            {"zh": "学习中", "en": "Studying"},
    "phase_break":            {"zh": "休息中", "en": "Resting"},
    "phase_paused":           {"zh": "已暂停", "en": "Paused"},
    "phase_reset":            {"zh": "已停止", "en": "Stopped"},
    "btn_p":                  {"zh": "p:暂停", "en": "p:Pause"},
    "btn_s":                  {"zh": "s:停止", "en": "s:Stop"},
    "btn_r":                  {"zh": "r:恢复", "en": "r:Resume"},
    "btn_d":                  {"zh": "d:退出", "en": "d:Quit"},
    "header_started":         {"zh": "  番茄钟已启动", "en": "  Pomodoro Started"},
    "header_study_dur":       {"zh": "  学习时长: ", "en": "  Study: "},
    "header_break_dur":       {"zh": "  休息时长: ", "en": "  Break:  "},
    "header_repeat":          {"zh": "  重复次数: ", "en": "  Repeat: "},
    "unlimited":              {"zh": "无限制", "en": "unlimited"},
    "notify_title":           {"zh": "番茄钟", "en": "Pomodoro"},
    "notify_start":           {"zh": "开始专注学习！", "en": "Time to focus!"},
    "notify_study_done":      {"zh": "学习阶段结束，休息一下吧！", "en": "Study complete, take a break!"},
    "notify_break_done":      {"zh": "休息结束，继续加油！", "en": "Break over, let's go!"},
    "summary_finished":       {"zh": "  番茄钟结束！", "en": "  Pomodoro Finished!"},
    "summary_studies":        {"zh": "  完成学习 {} 次", "en": "  Studies completed: {}"},
    "summary_breaks":         {"zh": "  完成休息 {} 次", "en": "  Breaks completed: {}"},
    "summary_total":          {"zh": "  总学习时长: ", "en": "  Total study: "},
    "app_desc":               {"zh": "命令行番茄钟工具", "en": "Terminal Pomodoro Timer"},
    "arg_study_help":         {"zh": "学习时长 (hh:mm:ss)，默认 01:00:00", "en": "Study duration (hh:mm:ss), default 01:00:00"},
    "arg_break_help":         {"zh": "休息时长 (hh:mm:ss)，默认 00:10:00", "en": "Break duration (hh:mm:ss), default 00:10:00"},
    "arg_repeat_help":        {"zh": "重复次数，-1 表示无限制，默认 -1", "en": "Number of repeats, -1 for unlimited (default)"},
    "epilog_examples":        {"zh": "示例:", "en": "Examples:"},
    "exiting":                {"zh": "正在退出...", "en": "Exiting..."},
}


def t(key, *args):
    entry = _T.get(key, {})
    text = entry.get(LANG) or entry.get("en", key)
    if args:
        return text.format(*args)
    return text



# ============================================================
# ANSI 颜色与样式
# ============================================================
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    MAGENTA = "\033[95m"

    @staticmethod
    def apply(text, *colors):
        prefix = "".join(colors)
        return f"{prefix}{text}{Colors.RESET}"


# ============================================================
# 工具函数
# ============================================================
def parse_duration(s):
    parts = s.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError(t("err_format", s))
    try:
        h, m, sec = map(int, parts)
    except ValueError:
        raise argparse.ArgumentTypeError(t("err_parse", s))
    if h < 0 or m < 0 or sec < 0:
        raise argparse.ArgumentTypeError(t("err_negative"))
    if m >= 60 or sec >= 60:
        raise argparse.ArgumentTypeError(t("err_range"))
    total = h * 3600 + m * 60 + sec
    if total == 0:
        raise argparse.ArgumentTypeError(t("err_zero"))
    return total


def format_duration(seconds):
    """将秒数格式化为 hh:mm:ss 字符串。"""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def send_notification(title, message):
    """发送系统通知（根据平台分发）。"""
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.run(
                ["osascript", "-e", f'display notification "{message}" with title "{title}"'],
                capture_output=True,
            )
        elif system == "Windows":
            try:
                from win10toast import ToastNotifier

                ToastNotifier().show_toast(title, message, duration=5, threaded=True)
            except ImportError:
                sys.stdout.write(f"\a>>> {title}: {message} <<<\n")
                sys.stdout.flush()
        elif system == "Linux":
            subprocess.run(["notify-send", title, message], capture_output=True)
    except Exception:
        pass


# ============================================================
# 番茄钟核心逻辑
# ============================================================
class PomodoroTimer:
    def __init__(self, study_seconds, break_seconds, repeat_count):
        self.study_seconds = study_seconds
        self.break_seconds = break_seconds
        self.repeat_count = repeat_count  # -1 表示无限制
        self.study_count = 0
        self.break_count = 0
        self.pause_event = threading.Event()
        self.pause_event.set()  # 初始状态：运行中
        self.quit_flag = False   # d: 退出程序
        self.reset_flag = False  # s: 停止当前阶段，重置到学习中
        self.command = None
        self.command_lock = threading.Lock()
        self._input_buf = ""
        self._first_display = True
        self._original_tcattr = None

    # ----- 终端设置 -----
    def _setup_terminal(self):
        if not sys.stdin.isatty():
            return
        fd = sys.stdin.fileno()
        self._original_tcattr = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        # 只禁用回显和行缓冲，保留输出处理(OPOST/ONLCR)和信号处理(ISIG)
        new[3] &= ~termios.ECHO
        new[3] &= ~termios.ICANON
        new[6][termios.VMIN] = 1
        new[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, new)

    def _restore_terminal(self):
        if self._original_tcattr is None:
            return
        try:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self._original_tcattr)
        except Exception:
            pass

    # ----- 命令监听（后台线程）-----
    def _input_listener(self):
        if not sys.stdin.isatty():
            self._input_listener_line()
        else:
            self._input_listener_raw()

    def _input_listener_line(self):
        while not self.quit_flag:
            try:
                cmd = sys.stdin.readline().strip().lower()
            except (EOFError, OSError):
                break
            if not cmd:
                continue
            self._input_buf = ""
            with self.command_lock:
                self.command = cmd
            if cmd == "d":
                self.quit_flag = True
                self.pause_event.set()
                break
            elif cmd == "s":
                self.reset_flag = True
                self.pause_event.set()
            elif cmd in ("p", "pause"):
                self.pause_event.clear()
            elif cmd in ("r", "restart"):
                self.pause_event.set()
                self.reset_flag = False

    def _input_listener_raw(self):
        buf = ""
        while not self.quit_flag:
            try:
                ch = sys.stdin.read(1)
            except (EOFError, OSError):
                break

            if ch in ("\r", "\n"):
                cmd = buf.strip().lower()
                buf = ""
                self._input_buf = ""
                if not cmd:
                    continue
                with self.command_lock:
                    self.command = cmd
                if cmd == "d":
                    self.quit_flag = True
                    self.pause_event.set()
                    break
                elif cmd == "s":
                    self.reset_flag = True
                    self.pause_event.set()
                elif cmd in ("p", "pause"):
                    self.pause_event.clear()
                elif cmd in ("r", "restart"):
                    self.pause_event.set()
                    self.reset_flag = False
            elif ch in ("\x7f", "\x08"):
                if buf:
                    buf = buf[:-1]
                    self._input_buf = buf
            elif ch == "\x03":
                self.quit_flag = True
                self.pause_event.set()
                break
            elif len(ch) == 1 and ch.isprintable():
                buf += ch
                self._input_buf = buf

    # ----- 显示 -----
    def _display(self, phase, remaining_seconds):
        study_str = Colors.apply(t("studied", self.study_count), Colors.CYAN, Colors.BOLD)
        break_str = Colors.apply(t("rested", self.break_count), Colors.GREEN, Colors.BOLD)

        if phase == "study":
            phase_color = Colors.CYAN
            phase_text = t("phase_study")
        elif phase == "break":
            phase_color = Colors.GREEN
            phase_text = t("phase_break")
        elif phase == "paused":
            phase_color = Colors.YELLOW
            phase_text = t("phase_paused")
        elif phase == "reset":
            phase_color = Colors.YELLOW
            phase_text = t("phase_reset")
        else:
            phase_color = Colors.RESET
            phase_text = phase

        countdown = Colors.apply(format_duration(remaining_seconds), phase_color, Colors.BOLD)
        phase_label = Colors.apply(phase_text, phase_color)

        p_btn = Colors.apply(t("btn_p"), Colors.YELLOW)
        s_btn = Colors.apply(t("btn_s"), Colors.RED)
        r_btn = Colors.apply(t("btn_r"), Colors.GREEN)
        d_btn = Colors.apply(t("btn_d"), Colors.RED)

        hint = f"{p_btn} {s_btn} {r_btn} {d_btn}"
        if self._input_buf:
            hint += f"  > {self._input_buf}"

        line1 = f"{study_str}  |  {break_str}"
        line2 = f"{phase_label}  {countdown}"
        line3 = hint

        if self._first_display:
            self._first_display = False
            sys.stdout.write(f"{line1}\n{line2}\n{line3}\n")
        else:
            sys.stdout.write(f"\033[3A\r\033[K{line1}\n\r\033[K{line2}\n\r\033[K{line3}\n")
        sys.stdout.flush()

    def _process_command(self):
        with self.command_lock:
            cmd = self.command
            self.command = None
        if cmd is None:
            return
        if cmd == "d":
            self.quit_flag = True
            self.pause_event.set()
        elif cmd == "s":
            self.reset_flag = True
            self.pause_event.set()
        elif cmd in ("p", "pause"):
            self.pause_event.clear()
        elif cmd in ("r", "restart"):
            self.pause_event.set()
            self.reset_flag = False

    # ----- 倒计时 -----
    def _countdown(self, phase, total_seconds):
        remaining = total_seconds
        while not self.quit_flag and not self.reset_flag:
            if not self.pause_event.is_set():
                self._display("paused", remaining)
                self._process_command()
                time.sleep(0.3)
                continue

            self._display(phase, remaining)
            self._process_command()

            if self.quit_flag or self.reset_flag:
                return False

            if remaining <= 0:
                break

            time.sleep(1)
            remaining -= 1

        return not (self.quit_flag or self.reset_flag)

    # ----- 主循环 -----
    def run(self):
        self._setup_terminal()
        try:
            # 启动命令监听线程
            listener = threading.Thread(target=self._input_listener, daemon=True)
            listener.start()

            # 初始提示
            print(Colors.apply("=" * 45, Colors.MAGENTA))
            print(Colors.apply(t("header_started"), Colors.BOLD))
            print(t("header_study_dur") + Colors.apply(format_duration(self.study_seconds), Colors.CYAN))
            print(t("header_break_dur") + Colors.apply(format_duration(self.break_seconds), Colors.GREEN))
            rep_str = t("unlimited") if self.repeat_count == -1 else str(self.repeat_count)
            print(t("header_repeat") + Colors.apply(rep_str, Colors.YELLOW))
            print(Colors.apply("=" * 45, Colors.MAGENTA))
            sys.stdout.flush()
            time.sleep(1)

            send_notification(t("notify_title"), t("notify_start"))

            while not self.quit_flag:
                # ---- 重置等待: s 命令后等待 r 重新开始 ----
                if self.reset_flag:
                    self.pause_event.clear()
                    while not self.quit_flag and not self.pause_event.is_set():
                        self._display("reset", self.study_seconds)
                        self._process_command()
                        time.sleep(0.3)
                    if self.quit_flag:
                        break
                    if self.reset_flag:
                        continue  # s 再次被按下，继续等待
                    self.pause_event.set()

                # ---- 学习阶段 ----
                if not self._countdown("study", self.study_seconds):
                    if self.quit_flag:
                        break
                    continue  # reset_flag 成立，回到重置等待

                self.study_count += 1
                self._display("study", 0)

                # 检查重复次数
                if self.repeat_count > 0 and self.study_count >= self.repeat_count:
                    break

                send_notification(t("notify_title"), t("notify_study_done"))

                # ---- 休息阶段 ----
                if not self._countdown("break", self.break_seconds):
                    if self.quit_flag:
                        break
                    self.reset_flag = True
                    continue  # 回到重置等待

                self.break_count += 1
                self._display("break", 0)

                send_notification(t("notify_title"), t("notify_break_done"))

            # ---- 结束 ----
            self.quit_flag = True
            self.pause_event.set()
            sys.stdout.write("\n\n")
            print(Colors.apply("=" * 45, Colors.MAGENTA))
            print(Colors.apply(t("summary_finished"), Colors.BOLD))
            print(Colors.apply(t("summary_studies", self.study_count), Colors.CYAN))
            print(Colors.apply(t("summary_breaks", self.break_count), Colors.GREEN))
            total_study = self.study_count * self.study_seconds
            print(t("summary_total") + Colors.apply(format_duration(total_study), Colors.CYAN))
            print(Colors.apply("=" * 45, Colors.MAGENTA))
        finally:
            self._restore_terminal()


# ============================================================
# 命令行参数
# ============================================================
def build_parser():
    epilog_text = f"""
{t("epilog_examples")}
  %(prog)s
  %(prog)s --study 00:25:00 --break 00:05:00 --repeat 4
  %(prog)s -s 00:50:00 -b 00:15:00 -r 2
    """
    parser = argparse.ArgumentParser(
        description=t("app_desc"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog_text,
    )
    parser.add_argument(
        "-s", "--study",
        type=parse_duration,
        default="01:00:00",
        help=t("arg_study_help"),
    )
    parser.add_argument(
        "-b", "--break",
        type=parse_duration,
        default="00:10:00",
        help=t("arg_break_help"),
        dest="break_duration",
    )
    parser.add_argument(
        "-r", "--repeat",
        type=int,
        default=-1,
        help=t("arg_repeat_help"),
    )
    return parser


# ============================================================
# 入口
# ============================================================
def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.repeat < -1 or args.repeat == 0:
        parser.error(t("err_repeat"))

    timer = PomodoroTimer(
        study_seconds=args.study,
        break_seconds=args.break_duration,
        repeat_count=args.repeat,
    )

    def handle_signal(sig, frame):
        timer.quit_flag = True
        timer.pause_event.set()
        timer._restore_terminal()
        sys.stdout.write(f"\n\n{t('exiting')}\n")
        sys.stdout.flush()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    timer.run()


if __name__ == "__main__":
    main()
