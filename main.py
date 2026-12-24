import threading
import time

import numpy as np
from jnius import autoclass
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics.texture import Texture
from kivy.properties import NumericProperty, BooleanProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.slider import Slider

Bus = autoclass('org.venice.ffassist.Bus')
TouchService = autoclass('org.venice.ffassist.TouchService')
PermActivity = autoclass('org.venice.ffassist.PermActivity')
PythonActivity = autoclass('org.kivy.android.PythonActivity')
Intent = autoclass('android.content.Intent')
Settings = autoclass('android.provider.Settings')


def detect(rgb):
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    mask = (r > 110) & (g < 90) & (b < 90)
    h, w = mask.shape
    boxes = []
    for y in range(h):
        idx = np.flatnonzero(mask[y])
        if idx.size < 4:
            continue
        start = prev = idx[0]
        for i in idx[1:]:
            if i - prev > 2:
                if prev - start >= 4:
                    boxes.append([start, y, prev - start, 2])
                start = i
            prev = i
        if prev - start >= 4:
            boxes.append([start, y, prev - start, 2])

    out = []
    for bx, by, bw, bh in boxes:
        cx, cy = bx + bw / 2, by + bh / 2
        hit = False
        for o in out:
            if abs(cx - (o[0] + o[2] / 2)) < 14 and abs(cy - (o[1] + o[3] / 2)) < 8:
                x1, y1 = min(bx, o[0]), min(by, o[1])
                x2 = max(bx + bw, o[0] + o[2])
                y2 = max(by + bh, o[1] + o[3])
                o[:] = [x1, y1, x2 - x1, y2 - y1]
                hit = True
                break
        if not hit:
            out.append([bx, by, bw, bh])
    return [b for b in out if b[2] >= 8 and b[2] / max(b[3], 1) >= 1.6 and b[2] < 120]


class Engine(threading.Thread):
    def __init__(self, cfg, push):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.push = push
        self.running = True
        self.fps = 0.0

    def run(self):
        n, t0 = 0, time.time()
        while self.running:
            data = Bus.frame()
            if data is None:
                time.sleep(0.05)
                continue
            w, h = Bus.fw(), Bus.fh()
            if w < 10 or h < 10:
                time.sleep(0.05)
                continue
            try:
                arr = np.frombuffer(bytes(data), np.uint8).reshape(h, w, 3)
            except Exception:
                time.sleep(0.05)
                continue

            cx, cy = w // 2, h // 2
            f = int(self.cfg['fov'] * w / max(1, Bus.scrw()))
            x1, y1 = max(0, cx - f), max(0, cy - f)
            crop = arr[y1:y1 + 2 * f, x1:x1 + 2 * f]

            boxes = [[x + x1, y + y1, bw, bh] for x, y, bw, bh in detect(crop)]
            target, best = None, 1e9
            for bx, by, bw, bh in boxes:
                ax, ay = bx + bw / 2, by + bh + self.cfg['offset']
                d = ((ax - cx) ** 2 + (ay - cy) ** 2) ** 0.5
                if d < best:
                    best, target = d, (ax, ay)

            flat = [v for b in boxes for v in b]
            Bus.setBoxes(flat, target is not None,
                         target[0] if target else 0, target[1] if target else 0)

            if Bus.aiming() and target and TouchService.I is not None:
                ex, ey = target[0] - cx, target[1] - cy
                if (ex * ex + ey * ey) ** 0.5 > self.cfg['deadzone']:
                    s = self.cfg['strength']
                    TouchService.I.swipe(cx, cy, cx + ex * s, cy + ey * s,
                                         int(self.cfg['duration']))

            n += 1
            if time.time() - t0 >= 1:
                self.fps = n / (time.time() - t0)
                n, t0 = 0, time.time()
            self.push(arr, boxes, target)
            time.sleep(self.cfg['delay'])


class Root(BoxLayout):
    pass


class FFApp(App):
    def build(self):
        self.cfg = {'fov': 300, 'strength': 0.5, 'duration': 60,
                    'offset': 12, 'deadzone': 4, 'delay': 0.06}
        self.engine = None
        self.tex = None

        root = BoxLayout(orientation='horizontal', padding=8, spacing=8)
        left = BoxLayout(orientation='vertical', size_hint_x=0.42, spacing=4)

        left.add_widget(Label(text='FF ASSIST', color=(0.29, 0.87, 0.5, 1),
                              font_size='20sp', bold=True))
        self.info = Label(text='جاهز', color=(1, 0.7, 0.3, 1), font_size='12sp')
        left.add_widget(self.info)

        left.add_widget(Button(text='تفعيل خدمة اللمس', on_press=self.enable_acc))
        left.add_widget(Button(text='بدء الالتقاط', on_press=self.start))
        left.add_widget(Button(text='إيقاف', on_press=self.stop))

        for label, key, lo, hi, res in (
                ('مجال الرؤية', 'fov', 120, 500, 10),
                ('قوة السحب', 'strength', 0.1, 1.0, 0.05),
                ('مدة السحبة', 'duration', 30, 180, 10),
                ('ارتفاع التصويب', 'offset', 0, 50, 1)):
            left.add_widget(Label(text=label, color=(0.8, 0.8, 0.8, 1), font_size='12sp'))
            s = Slider(min=lo, max=hi, value=self.cfg[key], step=res)
            s.bind(value=lambda _i, v, k=key: self.cfg.__setitem__(k, v))
            left.add_widget(s)

        self.img = Image(allow_stretch=True, keep_ratio=True)
        root.add_widget(left)
        root.add_widget(self.img)
        Clock.schedule_interval(self.tick, 0.4)
        return root

    def enable_acc(self, *_):
        act = PythonActivity.mActivity
        act.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        self.info.text = 'فعّل FF Assist ثم ارجع'

    def start(self, *_):
        try:
            act = PythonActivity.mActivity
            act.startActivity(Intent(act, PermActivity))
            self.info.text = 'وافق على التقاط الشاشة'
            if not self.engine:
                self.engine = Engine(self.cfg, self.push)
                self.engine.start()
        except Exception as e:
            self.info.text = str(e)[:60]

    def stop(self, *_):
        if self.engine:
            self.engine.running = False
            self.engine = None
        self.info.text = 'متوقف'

    def push(self, arr, boxes, target):
        Clock.schedule_once(lambda _d: self.draw(arr, boxes, target), 0)

    def draw(self, arr, boxes, target):
        h, w = arr.shape[:2]
        try:
            if self.tex is None or self.tex.size != [w, h]:
                self.tex = Texture.create(size=(w, h), colorfmt='rgb')
            buf = arr.copy()
            for bx, by, bw, bh in boxes:
                x2, y2 = min(w - 1, bx + bw), min(h - 1, by + bh)
                buf[max(0, by):y2, max(0, bx):x2, 1] = 255
            if target:
                tx, ty = int(target[0]), int(target[1])
                buf[max(0, ty - 1):ty + 2, max(0, tx - 8):tx + 8] = (255, 0, 0)
            self.tex.blit_buffer(buf.tobytes(), colorfmt='rgb', bufferfmt='ubyte')
            self.tex.flip_vertical()
            self.img.texture = self.tex
        except Exception:
            pass

    def tick(self, _dt):
        if self.engine:
            self.info.text = f"{self.engine.fps:.1f} fps | تصويب: {'مفعّل' if Bus.aiming() else 'متوقف'}"


if __name__ == '__main__':
    FFApp().run()