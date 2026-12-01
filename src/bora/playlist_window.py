"""학습 패널을 가리지 않는 독립 재생목록 창."""
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk


class PlaylistWindow(Gtk.Window):
    def __init__(self, owner):
        super().__init__(title='재생목록', transient_for=owner, destroy_with_parent=True,
                         default_width=620, default_height=620)
        self.owner = owner
        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Label(label='재생목록'))
        self.set_titlebar(header)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                       margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.set_child(root)
        row = Gtk.Box(spacing=6)
        self.folder = Gtk.Button(label='폴더 열기')
        self.folder.connect('clicked', lambda *_: owner.choose_folder())
        self.append_folder = Gtk.Button(label='폴더 추가')
        self.append_folder.connect('clicked', lambda *_: owner.choose_folder(append=True))
        self.network = Gtk.Button(label='네트워크 폴더')
        self.network.connect('clicked', lambda *_: owner.choose_network())
        for w in (self.folder, self.append_folder, self.network):
            row.append(w)
        root.append(row)
        self.continuous = Gtk.CheckButton(label='연속 재생')
        self.continuous.set_active(owner.queue.continuous)
        self.continuous.connect('toggled', self._continuous)
        root.append(self.continuous)
        root.append(Gtk.Label(label='이 폴더의 영상·음성만 등록 · 하위 폴더 제외 · 현재 세션에 보관',
                              xalign=0, wrap=True, css_classes=['dim-label']))
        state = Gtk.Box(spacing=8)
        self.spinner = Gtk.Spinner()
        self.status = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        self.cancel = Gtk.Button(label='읽기 취소', sensitive=False)
        self.cancel.connect('clicked', lambda *_: owner.cancel_folder())
        for w in (self.spinner, self.status, self.cancel):
            state.append(w)
        root.append(state)
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=180,
                                   hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(self.rows)
        root.append(scroll)
        controls = Gtk.Box(spacing=6)
        self.previous = Gtk.Button(label='이전')
        self.previous.connect('clicked', lambda *_: owner.queue_step(-1))
        self.next = Gtk.Button(label='다음')
        self.next.connect('clicked', lambda *_: owner.queue_step(1))
        self.clear = Gtk.Button(label='목록 비우기')
        self.clear.connect('clicked', lambda *_: self._clear())
        for w in (self.previous, self.next, self.clear):
            controls.append(w)
        root.append(controls)
        self.connect('close-request', self._close)
        self.refresh()

    def _continuous(self, button):
        self.owner.queue.continuous = button.get_active()
        self.owner._queue_eof_handled = self.owner._media_generation

    def _clear(self):
        self.owner.queue.items.clear()
        self.owner.queue.current = None
        self.owner._queue_changed('목록을 비웠습니다. 현재 영상은 계속 재생합니다.')

    def _close(self, *_):
        self.owner.cancel_folder()
        self.set_visible(False)
        return True

    def refresh(self, message=None):
        queue = self.owner.queue
        busy = self.owner._folder_scan is not None
        self.spinner.set_spinning(busy)
        self.cancel.set_sensitive(busy)
        self.previous.set_sensitive(queue.adjacent(-1) is not None)
        self.next.set_sensitive(queue.adjacent(1) is not None)
        index = queue.index
        self.status.set_text(message or ('폴더를 읽고 있습니다…' if busy else
            f'{len(queue.items)}개 · ' + (f'{index + 1}번째 재생 중' if index is not None else '항목을 선택하세요')))
        while self.rows.get_first_child():
            self.rows.remove(self.rows.get_first_child())
        for i, item in enumerate(queue.items):
            row = Gtk.Box(spacing=6)
            label = ('▶ ' if item.key == queue.current else '') + f'{i + 1}. {item.path.name}'
            button = Gtk.Button(hexpand=True, has_frame=False)
            button.set_child(Gtk.Label(label=label, xalign=0, ellipsize=3))
            button.set_tooltip_text(item.path.name)
            button.connect('clicked', lambda _b, key=item.key: self.owner.queue_play(key))
            row.append(button)
            for text, action in (('↑', lambda key=item.key: self._move(key, -1)),
                                 ('↓', lambda key=item.key: self._move(key, 1)),
                                 ('제거', lambda key=item.key: self._remove(key))):
                control = Gtk.Button(label=text)
                control.set_tooltip_text({'↑':'위로 이동', '↓':'아래로 이동', '제거':'목록에서 제거'}[text])
                control.connect('clicked', lambda _b, action=action: action())
                row.append(control)
            self.rows.append(row)

    def _move(self, key, delta):
        self.owner.queue.move(key, delta)
        self.owner._queue_changed()

    def _remove(self, key):
        current = self.owner.queue.current == key
        self.owner.queue.remove(key)
        self.owner._queue_changed('현재 영상은 계속 재생합니다. 다음 항목을 선택하세요.' if current else None)
