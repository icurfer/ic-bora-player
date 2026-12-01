"""실행 중 재생목록과 취소 가능한 폴더 열거. 디코딩은 Player에 위임한다."""
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

MEDIA_SUFFIXES = frozenset('.mkv .mp4 .m4v .avi .mov .webm .wmv .flv .mpeg .mpg .ts .mts .m2ts .ogv .3gp .vob .mxf .m2v .m2t .f4v .ogm .rm .rmvb .asf .divx .mjpeg .mjpg .qt .mka .aiff .aif .ape .alac .ac3 .dts .caf .mp3 .m4a .aac .flac .wav .ogg .opus .wma'.split())


def natural_key(name):
    text = unicodedata.normalize('NFC', name).casefold()
    return tuple((1, int(p)) if p.isdecimal() else (0, p)
                 for p in re.split(r'(\d+)', text)) + ((0, name),)


@dataclass(frozen=True)
class Item:
    path: Path
    key: str

    @classmethod
    def from_path(cls, path):
        from .network import media_identity
        path = Path(path)
        return cls(path, media_identity(path))


class Queue:
    LIMIT = 5000

    def __init__(self):
        self.items = []
        self.current = None
        self.continuous = False

    def add(self, items, *, replace=False):
        updated = [] if replace else list(self.items)
        positions = {item.key: i for i, item in enumerate(updated)}
        for item in items:
            if item.key in positions:
                updated[positions[item.key]] = item  # 재접속으로 바뀐 읽기 경로만 갱신한다.
            else:
                positions[item.key] = len(updated)
                updated.append(item)
        if len(updated) > self.LIMIT:
            raise ValueError('목록은 5000개까지 등록할 수 있습니다. 폴더를 나눠 주세요.')
        self.items = updated
        if replace:
            self.current = None

    @property
    def index(self):
        return next((i for i, item in enumerate(self.items) if item.key == self.current), None)

    def adjacent(self, delta):
        i = self.index
        if i is not None and 0 <= i + delta < len(self.items):
            return self.items[i + delta]
        return None

    def remove(self, key):
        self.items = [item for item in self.items if item.key != key]
        if self.current == key:
            self.current = None

    def move(self, key, delta):
        i = next((i for i, item in enumerate(self.items) if item.key == key), None)
        if i is not None and 0 <= i + delta < len(self.items):
            self.items[i], self.items[i + delta] = self.items[i + delta], self.items[i]


class FolderScan:
    """GIO는 배치 단위로 읽고 UI만 취소한다. 커널 I/O 강제 종료를 보장하지 않는다."""
    MAX_ENTRIES = 10000
    TIMEOUT_MS = 15000

    def __init__(self, file, local_root, done):
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.file, self.root, self.done = file, Path(local_root).resolve(), done
        from .network import remote_uri
        self.remote = remote_uri(self.root)
        self.cancel = Gio.Cancellable()
        self.iterator = None
        self.finished = False
        self.names = []
        self.seen = 0
        self.timer = GLib.timeout_add(self.TIMEOUT_MS, self._timeout)
        file.enumerate_children_async('standard::name,standard::type,standard::is-symlink',
            Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, GLib.PRIORITY_DEFAULT,
            self.cancel, self._opened)

    def _timeout(self):
        self.timer = 0
        self._finish(None, '폴더 읽기 시간이 초과됐습니다. 연결을 확인하고 다시 시도하세요.')
        return False

    def stop(self):
        self._finish(None, '폴더 읽기를 취소했습니다. 기존 목록을 유지합니다.')

    def _finish(self, result, message=''):
        if self.finished:
            return
        self.finished = True
        self.cancel.cancel()
        if self.timer:
            self.GLib.source_remove(self.timer)
            self.timer = 0
        if self.iterator:
            self.iterator.close_async(self.GLib.PRIORITY_DEFAULT, None, None)
        self.done(result, message)

    def _opened(self, source, result):
        try:
            iterator = source.enumerate_children_finish(result)
            if self.finished:
                iterator.close_async(self.GLib.PRIORITY_DEFAULT, None, None)
                return
            self.iterator = iterator
            self._next()
        except self.GLib.Error:
            self._finish(None, '폴더를 읽지 못했습니다. 연결 상태와 읽기 권한을 확인하세요.')

    def _next(self):
        self.iterator.next_files_async(100, self.GLib.PRIORITY_DEFAULT, self.cancel, self._batch)

    def _batch(self, source, result):
        try:
            infos = source.next_files_finish(result)
            if self.finished:
                return
            self.seen += len(infos)
            for info in infos:
                name = info.get_name()
                if (not info.get_is_symlink() and info.get_file_type() == self.Gio.FileType.REGULAR
                        and Path(name).suffix.lower() in MEDIA_SUFFIXES):
                    self.names.append(name)
            if self.seen > self.MAX_ENTRIES or len(self.names) > Queue.LIMIT:
                self._finish(None, '폴더에 항목이 너무 많습니다. 폴더를 나눠 등록하세요. 기존 목록을 유지합니다.')
            elif infos:
                self._next()
            else:
                names = sorted(self.names, key=natural_key)
                from urllib.parse import quote
                self._finish([Item(self.root / name, self.remote.rstrip('/') + '/' + quote(name, safe='')
                                   if self.remote else str(self.root / name)) for name in names])
        except (self.GLib.Error, OSError, ValueError):
            self._finish(None, '목록을 읽지 못했습니다. 연결을 확인하고 다시 시도하세요.')
