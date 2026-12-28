# -*- coding: utf-8 -*-
# MonstNewApp main.py — APK から復元 + 「全機能(隠し)メニュー」追加 + iOS保存先シム
import os, queue, random, re, threading, traceback

# ===== iOS 用: 保存先を Documents に寄せる =====
import sys, builtins
if "ios" in sys.platform.lower() or os.environ.get("KIVY_BUILD"):
    _DOCS = os.path.join(os.path.expanduser("~"), "Documents")
    os.makedirs(_DOCS, exist_ok=True)
    _orig_open = builtins.open
    def _ios_open(file, mode="r", *a, **kw):
        if isinstance(file, (str, bytes, os.PathLike)):
            p = os.fspath(file)
            if isinstance(p, bytes):
                p = p.decode()
            base = os.path.join(_DOCS, os.path.basename(p))
            if any(c in str(mode) for c in "wax+"):
                if os.path.isabs(p) and not p.startswith(_DOCS):
                    file = base                      # 書き込みは Documents へ
            elif not p.startswith(_DOCS) and base.endswith((".json", ".txt")) and os.path.exists(base):
                file = base                          # 設定json/txtは Documents を優先で読む
        return _orig_open(file, mode, *a, **kw)
    builtins.open = _ios_open
    os.environ.setdefault("SSL_CERT_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "cacert.pem"))
# =============================================

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.text import LabelBase
from kivy.graphics import Color, InstructionGroup, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

_BASE = os.path.dirname(os.path.abspath(__file__))


def _setup_ca_bundle(base_dir):
    import ssl
    existing = getattr(ssl, "_monst_ca_file", None)
    if existing and os.path.exists(existing):
        return existing
    candidates = []
    try:
        import certifi
        candidates.append(certifi.where())
    except Exception:
        pass
    candidates.append(os.path.join(base_dir, "cacert.pem"))
    ca = next((c for c in candidates if c and os.path.exists(c)), None)
    if not ca:
        return None
    os.environ["SSL_CERT_FILE"] = ca
    orig = ssl.create_default_context
    def create_default_context(purpose=ssl.Purpose.SERVER_AUTH, cafile=None, capath=None, cadata=None):
        return orig(purpose, cafile=ca, capath=capath, cadata=cadata)
    ssl.create_default_context = create_default_context
    ssl._monst_ca_file = ca
    return ca


_CA_FILE = None
try:
    _CA_FILE = _setup_ca_bundle(_BASE)
except Exception:
    _CA_FILE = None

LabelBase.register(name="NotoJP", fn_regular=os.path.join(_BASE, "NotoSansJP-Regular.ttf"))
FONT = "NotoJP"
APP_VER = "v1.0.0"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")

core = None

GOLD = (0.96, 0.77, 0.26, 1)
CYAN = (0.16, 0.78, 0.91, 1)
TXT = (0.93, 0.95, 1, 1)


def _btn(text, handler, bg=(0.11, 0.15, 0.31, 1), height=64):
    b = Button(text=text, font_name=FONT, font_size=sp(16), size_hint_y=None, height=dp(height),
               background_color=bg, color=TXT, text_size=(None, None),
               halign="center", valign="middle", shorten=True, shorten_from="right")
    b.bind(on_press=lambda _i: handler())
    return b


def _label(text, size=14, color=TXT, height=30):
    return Label(text=text, font_name=FONT, font_size=sp(size), color=color, size_hint_y=None,
                 height=dp(height), halign="left", valign="middle", text_size=(dp(2000), None))


def _wrap_label(text, size=14, color=TXT):
    label = Label(text=text, font_name=FONT, font_size=sp(size), color=color, size_hint_y=None,
                  halign="left", valign="top")
    label.bind(width=lambda _i, w: setattr(label, "text_size", (w, None)))
    label.bind(texture_size=lambda _i, ts: setattr(label, "height", max(ts[1] + dp(4), dp(24))))
    return label


def _field(hint, password=False):
    return TextInput(font_name=FONT, font_size=sp(19), multiline=False, password=password,
                     hint_text=hint, size_hint_y=None, height=dp(64),
                     padding=(dp(12), dp(16)))


class GateWidget(Widget):
    def __init__(self, on_clear=None, on_count=None, **kw):
        super().__init__(**kw)
        self._built = False
        self._texture = None
        self.icons = []
        self.total = 0
        self.on_clear = on_clear
        self.on_count = on_count
        try:
            self._texture = CoreImage(os.path.join(_BASE, "gate_icon.png")).texture
        except Exception:
            self._texture = None
        self.bind(size=self._maybe_build)

    def _maybe_build(self, *_args):
        if self._built:
            return
        if self.width < dp(50) or self.height < dp(50):
            return
        self._built = True
        count = random.randint(810, 1919)
        self.total = count
        w, h = self.width, self.height
        with self.canvas:
            Color(0.05, 0.05, 0.1, 1)
            Rectangle(pos=(0, 0), size=(w, h))
        for _ in range(count):
            size = dp(random.uniform(56, 112))
            x = random.uniform(-size * 0.35, w - size * 0.65)
            y = random.uniform(-size * 0.35, h - size * 0.65)
            group = InstructionGroup()
            if self._texture is not None:
                group.add(Color(1, 1, 1, 1))
                group.add(Rectangle(texture=self._texture, pos=(x, y), size=(size, size)))
            else:
                group.add(Color(0.85, 0.2, 0.2, 1))
                group.add(Rectangle(pos=(x, y), size=(size, size)))
            self.canvas.add(group)
            self.icons.append([x, y, size, group])
        self.on_count(len(self.icons), self.total)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        for i in range(len(self.icons) - 1, -1, -1):
            x, y, size, group = self.icons[i]
            if x <= touch.x <= x + size and y <= touch.y <= y + size:
                self.canvas.remove(group)
                del self.icons[i]
                self.on_count(len(self.icons), self.total)
                if not self.icons:
                    self.on_clear()
                return True
        return True


class GateScreen(Screen):
    def __init__(self, on_clear=None, **kw):
        super().__init__(**kw)
        layout = FloatLayout()
        self.gate = GateWidget(on_clear=on_clear, on_count=self._set_count,
                               size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        layout.add_widget(self.gate)
        self.count_label = Label(text="アイコンを全部タップして消してね", font_name=FONT, font_size=sp(19),
                                 color=(1, 1, 1, 1), size_hint=(1, None), height=dp(52),
                                 pos_hint={"x": 0, "top": 1}, halign="center", valign="middle")
        with self.count_label.canvas.before:
            Color(0, 0, 0, 0.55)
            self._count_bg = Rectangle(pos=self.count_label.pos, size=self.count_label.size)
        self.count_label.bind(pos=lambda _i, v: setattr(self._count_bg, "pos", v))
        self.count_label.bind(size=lambda _i, v: setattr(self._count_bg, "size", v))
        layout.add_widget(self.count_label)
        self.add_widget(layout)

    def _set_count(self, remain, total):
        self.count_label.text = f"残り {remain} / {total} 個　全部消したら使えるよ"


class Bridge:
    def __init__(self, screen):
        self.screen = screen
        self.answers = queue.Queue()
        self.waiting = False
        self.stop_event = threading.Event()

    def log(self, text, tag=""):
        text = _ANSI.sub("", str(text))
        Clock.schedule_once(lambda _dt: self.screen.append_log(text))

    def update_status(self, snap):
        Clock.schedule_once(lambda _dt: self.screen.set_status(snap))

    def _wait(self):
        self.waiting = True
        try:
            while True:
                if self.stop_event.is_set():
                    raise core.ToolStopped("停止が要求されました")
                try:
                    return self.answers.get(timeout=0.2)
                except queue.Empty:
                    continue
        finally:
            self.waiting = False
            Clock.schedule_once(lambda _dt: self.screen.set_prompt("入力待ちではありません", False))

    def ask_gui(self, prompt, default=""):
        self.log(prompt.rstrip())
        Clock.schedule_once(lambda _dt: self.screen.set_prompt(prompt.strip() or "入力してください", False))
        value = self._wait()
        return value or default

    def ask_password_gui(self):
        Clock.schedule_once(lambda _dt: self.screen.set_prompt("パスワードを入力してください", True))
        return self._wait()


class MainScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.bridge = Bridge(self)
        self.worker = None

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))

        header = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))
        header.add_widget(_label("新規作成 " + APP_VER, 19, height=52))
        self.start_btn = _btn("▶ 開始", self.start_worker, bg=(0.96, 0.77, 0.26, 1), height=52)
        self.start_btn.color = (0.13, 0.09, 0, 1)
        self.stop_btn = _btn("■ 停止", self.request_stop, bg=(0.35, 0.12, 0.17, 1), height=52)
        self.stop_btn.disabled = True
        header.add_widget(self.start_btn)
        header.add_widget(self.stop_btn)
        root.add_widget(header)

        self.status_label = _label("ランク: - / オーブ: - / スタミナ: -", 13, height=26)
        root.add_widget(self.status_label)

        scroll = ScrollView(size_hint_y=0.3)
        menu = GridLayout(cols=2, spacing=dp(4), padding=dp(2), size_hint_y=None)
        menu.bind(minimum_height=menu.setter("height"))
        menu.add_widget(_label("新規作成", 15, GOLD))
        menu.add_widget(_label("", 30))
        for num, label in [("1", "新規作成(自動)"), ("2", "新規作成(メアド指定)")]:
            menu.add_widget(_btn(f"{num}. {label}", (lambda n=num: self.send(str(n)))))
        menu.add_widget(_label("作成後", 15, GOLD))
        menu.add_widget(_label("", 30))
        for num, label in [("1", "詳細を表示して保存"), ("2", "開催ガチャ (結果も保存)"),
                           ("3", "ファン玉ガチャ (結果も保存)"), ("4", "フレンドガチャ (結果も保存)")]:
            menu.add_widget(_btn(f"{num}. {label}", (lambda n=num: self.send(str(n)))))

        # ===== 追加：隠し機能（全機能メニュー） =====
        menu.add_widget(_label("全機能メニュー (隠し)", 15, GOLD))
        menu.add_widget(_label("", 30))
        menu.add_widget(_btn("★ 全機能モード起動 (ログイン選択〜24機能)", self.start_quest_worker, bg=CYAN, height=52))
        menu.add_widget(_btn("0. 戻る / 終了", (lambda: self.send("0")), height=52))
        extras = [("16", "16. デイリー一括受取"), ("21", "21. その他ガチャ"),
                  ("19", "19. 育成"), ("20", "20. 実・紋章・守護獣"),
                  ("18", "18. 売却・ショップ"), ("23", "23. 基本操作・アイテム"),
                  ("24", "24. 滅絶周回"), ("22", "22. オーブ自動回収"),
                  ("5", "5. 開催ガチャ(回数指定)"), ("7", "7. プレゼント受取"),
                  ("8", "8. ミッション受取"), ("9", "9. アカウント情報"),
                  ("12", "12. ラック合成"), ("17", "17. フレンド管理"),
                  ("6", "6. フレンドガチャ"), ("13", "13. 引き継ぎ/メアド変更")]
        for num, label in extras:
            menu.add_widget(_btn(label, (lambda n=num: self.send(n)), height=46))

        scroll.add_widget(menu)
        root.add_widget(scroll)

        self.prompt_label = _label("「開始」を押してください", 14, GOLD, 28)
        root.add_widget(self.prompt_label)

        self.log_scroll = ScrollView(size_hint_y=0.4, do_scroll_x=False)
        with self.log_scroll.canvas.before:
            Color(0.03, 0.04, 0.11, 1)
            self._log_bg = Rectangle(pos=self.log_scroll.pos, size=self.log_scroll.size)
        self.log_scroll.bind(pos=lambda _i, v: setattr(self._log_bg, "pos", v))
        self.log_scroll.bind(size=lambda _i, v: setattr(self._log_bg, "size", v))
        self.log_box = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(6), spacing=dp(4))
        self.log_box.bind(minimum_height=self.log_box.setter("height"))
        self.log_scroll.add_widget(self.log_box)
        self.log_scroll.bind(width=self._on_log_width)
        root.add_widget(self.log_scroll)

        row = BoxLayout(size_hint_y=None, height=dp(72), spacing=dp(4))
        self.entry = TextInput(font_name=FONT, font_size=sp(20), multiline=False,
                               padding=(dp(12), dp(18)))
        self.entry.bind(on_text_validate=lambda _i: self.send_entry())
        row.add_widget(self.entry)
        send_btn = _btn("送信", self.send_entry, bg=CYAN, height=72)
        send_btn.size_hint_x = None
        send_btn.width = dp(104)
        send_btn.font_size = sp(19)
        row.add_widget(send_btn)
        root.add_widget(row)

        row2 = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(4))
        for text, val in [("はい", "y"), ("いいえ", "n"), ("戻る0", "0")]:
            b = _btn(text, (lambda v=val: self.send(v)), height=64)
            b.font_size = sp(18)
            row2.add_widget(b)
        root.add_widget(row2)
        self.add_widget(root)

        self.append_log("新規作成と、詳細 (ガチャ結果含む) のtxt保存だけのアプリです。")
        self.append_log("「開始」を押して、新規作成の方法を選んでください。")
        self.append_log("作成したアカウントと詳細はDownloadにtxt保存されます。認証情報が含まれます。")
        if core.VERSION_OVERRIDE_STATUS:
            self.append_log(core.VERSION_OVERRIDE_STATUS)
        ca_status = getattr(core, "CA_SETUP_STATUS", "")
        if ca_status:
            self.append_log(ca_status)
        elif _CA_FILE:
            self.append_log("CA証明書を設定しました: " + _CA_FILE)
        else:
            self.append_log("CA証明書が見つかりませんでした")

    def _on_log_width(self, _inst, width):
        w = max(width - dp(12), dp(100))
        for child in self.log_box.children:
            child.text_size = (w, None)

    def append_log(self, text):
        follow = self.log_scroll.scroll_y <= 0.05
        w = max(self.log_scroll.width - dp(12), dp(100))
        label = Label(text=str(text), font_name=FONT, font_size=sp(14), color=TXT,
                      size_hint_y=None, halign="left", valign="top", text_size=(w, None))
        label.bind(texture_size=lambda _i, ts: setattr(label, "height", max(ts[1] + dp(4), dp(24))))
        self.log_box.add_widget(label)
        if len(self.log_box.children) > 400:
            self.log_box.remove_widget(self.log_box.children[-1])
        if follow:
            Clock.schedule_once(lambda _dt: setattr(self.log_scroll, "scroll_y", 0))

    def set_status(self, snap):
        labels = {"rank": "ランク", "money": "オーブ", "pt": "書庫ポイント",
                  "stamina": "スタミナ", "bell": "ベル", "proxy": "プロキシ"}
        parts = []
        for key, label in labels.items():
            val = snap.get(key)
            parts.append(f"{label}: {'-' if val is None else val}")
        self.status_label.text = " / ".join(parts)

    def set_prompt(self, text, password=False):
        self.prompt_label.text = text
        self.entry.text = ""
        self.entry.password = bool(password)

    def send(self, value):
        if not self.bridge.waiting:
            self.append_log("（入力待ちではないため送信しませんでした）")
            return
        if not self.entry.password:
            self.append_log(f"> {value}")
        self.bridge.answers.put(str(value))

    def send_entry(self):
        value = self.entry.text.strip()
        self.entry.text = ""
        self.send(value)

    def _start_thread(self, fn):
        self.bridge.stop_event.clear()
        core.clear_stop()
        self.start_btn.disabled = True
        self.stop_btn.disabled = False
        def _run():
            try:
                fn()
            except core.ToolStopped:
                self.bridge.log("停止しました。")
            except Exception as e:
                self.bridge.log("エラーで終了: %s: %s" % (type(e).__name__, e))
                self.bridge.log(traceback.format_exc()[-1500:])
            finally:
                Clock.schedule_once(lambda _dt: self._done())
        self.worker = threading.Thread(target=_run, daemon=True)
        self.worker.start()

    def start_worker(self):
        if self.worker is not None and self.worker.is_alive():
            return
        self._start_thread(core.simple_main)

    def start_quest_worker(self):
        """★隠し機能：ログイン選択＋全24機能メニュー（core.quest_main）を同じGUIで実行"""
        if self.worker is not None and self.worker.is_alive():
            self.append_log("（実行中です。「停止」してから起動してください）")
            return
        self._start_thread(core.quest_main)

    def _done(self):
        self.start_btn.disabled = False
        self.stop_btn.disabled = True
        self.set_prompt("入力待ちではありません")
        self.append_log("終了しました。「開始」で再開できます。")

    def request_stop(self):
        self.bridge.stop_event.set()
        core.request_stop()
        self.append_log("停止を要求しました。")


class SettingsScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        scroll = ScrollView(do_scroll_x=False)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8), size_hint_y=None)
        root.bind(minimum_height=root.setter("height"))
        root.add_widget(_wrap_label("設定 / バージョン", 21))
        self.current_label = _wrap_label("", 15, GOLD)
        root.add_widget(self.current_label)
        root.add_widget(_wrap_label(
            "ゲーム更新でバージョンが変わったら、ここでapp_version / api_version / 署名シークレットを1セットで変更できます。"
            "保存するとすぐ反映され、次回起動時も適用されます (monst_version.json)。", 13))
        root.add_widget(_wrap_label("アプリバージョン (例: 33.20)", 15))
        self.app_input = _field("33.20")
        root.add_widget(self.app_input)
        root.add_widget(_wrap_label("api_version (例: 3320)", 15))
        self.api_input = _field("3320")
        root.add_widget(self.api_input)
        root.add_widget(_wrap_label("request_hash_ver (例: 7)", 15))
        self.ver_input = _field("7")
        root.add_widget(self.ver_input)
        root.add_widget(_wrap_label("署名シークレット (変更する場合のみ入力。空欄なら現在のまま)", 15))
        self.secret_input = _field("空欄 = 現在のまま", password=True)
        root.add_widget(self.secret_input)
        save_btn = _btn("保存して適用", self.save_settings, bg=CYAN, height=68)
        save_btn.font_size = sp(19)
        save_btn.color = (0.02, 0.1, 0.13, 1)
        root.add_widget(save_btn)
        reset_btn = _btn("内蔵バージョンに戻す", self.reset_settings, bg=(0.35, 0.12, 0.17, 1), height=64)
        reset_btn.font_size = sp(17)
        root.add_widget(reset_btn)
        self.status_label = _wrap_label("", 14, (0.55, 0.95, 0.65, 1))
        root.add_widget(self.status_label)
        root.add_widget(_wrap_label("アプリ: 新規作成 " + APP_VER +
                                    "。機能は新規作成と、詳細 (ガチャ結果含む) のtxt保存だけです。", 13))
        root.add_widget(_wrap_label("このAPKには署名関係の秘密値が含まれるため、共有しないでください。", 13))
        back_btn = _btn("戻る", (lambda: setattr(self.manager, "current", "main")), height=64)
        back_btn.font_size = sp(18)
        root.add_widget(back_btn)
        scroll.add_widget(root)
        self.add_widget(scroll)

    def on_pre_enter(self, *_args):
        self.refresh()

    def _apply(self, cur):
        state = "上書き適用中" if cur.get("override_active") else "内蔵値"
        self.current_label.text = (
            f"現在: ms/{cur.get('app_version')} (api_version={cur.get('api_version')}, "
            f"request_hash_ver={cur.get('request_hash_ver')}) [{state}]\n"
            f"内蔵: ms/{cur.get('builtin_app_version')} (api_version={cur.get('builtin_api_version')})")
        self.app_input.text = str(cur.get("app_version"))
        self.api_input.text = str(cur.get("api_version"))
        self.ver_input.text = str(cur.get("request_hash_ver"))
        self.secret_input.text = ""

    def refresh(self):
        try:
            cur = core.current_version_settings()
        except Exception:
            cur = {"app_version": core.APP_VERSION, "api_version": core.API_VERSION,
                   "request_hash_ver": "7", "override_active": False,
                   "builtin_app_version": core.APP_VERSION, "builtin_api_version": core.API_VERSION}
        self._apply(cur)

    def save_settings(self):
        try:
            status = core.save_version_override(self.app_input.text, self.api_input.text,
                                                self.secret_input.text, self.ver_input.text)
            self.status_label.text = "保存しました。" + str(status)
            self.secret_input.text = ""
            self.refresh()
        except Exception as e:
            self.status_label.text = f"保存できませんでした: {e}"

    def reset_settings(self):
        try:
            self.status_label.text = str(core.clear_version_override())
            self.refresh()
        except Exception as e:
            self.status_label.text = f"戻せませんでした: {e}"


class MonstNewApp(App):
    def build(self):
        try:
            global core
            import monst_gui_core as _core
            core = _core
            sm = ScreenManager()
            def _gate_clear():
                sm.current = "main"
            gate = GateScreen(on_clear=_gate_clear, name="gate")
            main = MainScreen(name="main")
            core._GUI_APP = main.bridge          # ← 元APKの配線
            core.STATUS_CALLBACK = main.bridge.update_status
            settings_btn = _btn("設定 / バージョン",
                                (lambda: setattr(sm, "current", "settings")), height=48)
            main.children[0].add_widget(settings_btn, index=0)
            sm.add_widget(gate)
            sm.add_widget(main)
            sm.add_widget(SettingsScreen(name="settings"))
            sm.current = "gate"
            return sm
        except Exception:
            root = BoxLayout(orientation="vertical", padding=dp(10))
            root.add_widget(Label(text="起動エラー:\n" + traceback.format_exc()[-2000:],
                                  font_name=FONT, font_size=sp(13)))
            return root


if __name__ == "__main__":
    MonstNewApp().run()