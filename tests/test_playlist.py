from pathlib import Path
from types import SimpleNamespace
import time
import pytest
from bora.playlist import Item, Queue, FolderScan, natural_key


def items(*names):
    return [Item(Path('/sample') / n, n) for n in names]


def test_natural_sort_and_unicode():
    assert sorted(['강의10.mp4','강의2.mp4','강의1.mp4'], key=natural_key) == ['강의1.mp4','강의2.mp4','강의10.mp4']
    assert len(sorted(['A1.mp4','a01.mp4','a2.mp4','한글.mp4'], key=natural_key)) == 4


def test_queue_duplicates_order_current_remove_and_boundaries():
    queue = Queue()
    group = items(*(f'lecture-{i}' for i in range(25)))
    queue.add(group)
    queue.current = group[12].key
    queue.add(group)
    assert len(queue.items) == 25 and queue.index == 12
    queue.move(group[12].key,-1)
    assert queue.index == 11 and queue.adjacent(1) == group[11]
    queue.remove(group[0].key)
    assert queue.current == group[12].key
    queue.remove(queue.current)
    assert queue.index is None and queue.adjacent(1) is None
    queue.current = queue.items[-1].key
    assert queue.adjacent(1) is None
    queue.current = queue.items[0].key
    assert queue.adjacent(-1) is None


def test_limit_is_atomic(monkeypatch):
    queue = Queue()
    queue.add(items('one'))
    queue.current = 'one'
    monkeypatch.setattr(Queue,'LIMIT',2)
    with pytest.raises(ValueError):
        queue.add(items('two','three'))
    assert queue.items == items('one') and queue.current == 'one'


def pump_until(condition):
    from gi.repository import GLib
    end = time.monotonic()+3
    while not condition() and time.monotonic()<end:
        GLib.MainContext.default().iteration(False)
        time.sleep(.002)
    assert condition()


def test_async_folder_filters_orders_and_skips_symlinks(tmp_path):
    from gi.repository import Gio
    for name in ['lesson10.MP4','lesson2.mp4','lesson1.mp4','audio.flac','sub.srt','memo.md','list.m3u']:
        (tmp_path/name).touch()
    (tmp_path/'subdir').mkdir()
    (tmp_path/'link.mp4').symlink_to(tmp_path/'lesson1.mp4')
    result=[]
    FolderScan(Gio.File.new_for_path(str(tmp_path)),tmp_path,lambda *r:result.append(r))
    pump_until(lambda:result)
    assert [i.path.name for i in result[0][0]] == ['audio.flac','lesson1.mp4','lesson2.mp4','lesson10.MP4']
    assert result[0][1] == ''


@pytest.mark.parametrize('cancel',['stop','timeout'])
def test_scan_cancel_once_and_no_late_commit(tmp_path,cancel,monkeypatch):
    from gi.repository import Gio
    result=[]
    file=Gio.File.new_for_path(str(tmp_path))
    if cancel=='timeout':
        monkeypatch.setattr(FolderScan,'TIMEOUT_MS',1)
        file=SimpleNamespace(enumerate_children_async=lambda *args:None)
    scan=FolderScan(file,tmp_path,lambda *r:result.append(r))
    if cancel=='stop':scan.stop()
    pump_until(lambda:result)
    scan.stop()
    assert len(result)==1 and result[0][0] is None and scan.finished


def test_async_limit_and_missing_folder_are_errors(tmp_path,monkeypatch):
    from gi.repository import Gio
    for n in range(4):(tmp_path/f'{n}.mp4').touch()
    monkeypatch.setattr(FolderScan,'MAX_ENTRIES',2)
    for folder in (tmp_path,tmp_path/'missing'):
        result=[]
        FolderScan(Gio.File.new_for_path(str(folder)),folder,lambda *r:result.append(r))
        pump_until(lambda:result)
        assert result[0][0] is None and result[0][1]


def test_folder_remote_identity_preserves_uri_not_mount_path(tmp_path,monkeypatch):
    from gi.repository import Gio
    from bora import network
    monkeypatch.setattr(network,'_remote_roots',{})
    monkeypatch.setattr(network,'_remote_files',{})
    network.remember_remote(tmp_path,'sftp://viewer@nas.example.com:2222/share',root=True)
    (tmp_path/'영상 2.mp4').touch()
    result=[]
    FolderScan(Gio.File.new_for_path(str(tmp_path)),tmp_path,lambda *r:result.append(r))
    pump_until(lambda:result)
    assert result[0][0][0].key == network.media_identity(tmp_path/'영상 2.mp4')


def test_cli_second_argument_remains_subtitle(tmp_path):
    from bora.app import BoraApplication
    called=[]
    window=SimpleNamespace(open_path=lambda *a:called.append(a),open_folder=lambda p:called.append(('folder',p)))
    video,sub=tmp_path/'video.mp4',tmp_path/'video.srt'
    BoraApplication._open_in(window,[video,sub])
    assert called == [(video,sub)]
    BoraApplication._open_in(window,[tmp_path])
    assert called[-1] == ('folder',tmp_path)


def test_eof_transition_once_and_stop_error_loop_guards():
    from unittest.mock import Mock
    from bora.window import BoraWindow
    player=SimpleNamespace(eof_reached=True,load_error=False,loop_a=None,loop_b=None)
    queue=Queue();queue.continuous=True
    host=SimpleNamespace(player=player,queue=queue,_queue_stopped=False,
                         _queue_eof_handled=None,_media_generation=5,queue_step=Mock(return_value=False))
    BoraWindow._queue_tick(host);BoraWindow._queue_tick(host)
    host.queue_step.assert_called_once_with(1,automatic=True)
    for attr,value in (('_queue_stopped',True),('load_error',True),('loop_a',0),('loop_b',1)):
        target=host if attr=='_queue_stopped' else player
        original=getattr(target,attr);setattr(target,attr,value)
        host._queue_eof_handled=None;host.queue_step.reset_mock()
        BoraWindow._queue_tick(host);host.queue_step.assert_not_called()
        setattr(target,attr,original)


def test_blocked_transition_and_replacement_preserve_queue():
    from unittest.mock import Mock
    from bora.window import BoraWindow
    queue=Queue();queue.add(items('old'));queue.current='old'
    host=SimpleNamespace(queue=queue,open_path=Mock(return_value=False),_queue_changed=Mock())
    assert not BoraWindow.register_queue(host,items('new'))
    assert host.queue is queue and host.queue.current=='old'
    assert not BoraWindow.queue_play(host,'old')
    assert host.queue.current=='old'
    assert BoraWindow.register_queue(host,items('new'),append=True)
    assert host.queue.current=='old' and len(host.queue.items)==2


def test_remote_duplicate_refreshes_mount_path_without_reordering():
    queue=Queue()
    key='nfs://nas.example.com/export/video.mp4'
    queue.add([Item(Path('/old-mount/video.mp4'),key),*items('next')])
    queue.current=key
    queue.add([Item(Path('/new-mount/video.mp4'),key)])
    assert len(queue.items)==2 and queue.index==0
    assert queue.items[0].path==Path('/new-mount/video.mp4')


def test_folder_setup_error_keeps_existing_queue(tmp_path,monkeypatch):
    from unittest.mock import Mock
    from bora import window
    queue=Queue();queue.add(items('original'));queue.current='original'
    host=SimpleNamespace(queue=queue,_folder_request=1,_media_generation=2,
        player=SimpleNamespace(alive=True),cancel_folder=Mock(),show_playlist=Mock(),_queue_changed=Mock())
    def denied(*args):raise OSError('folder access fixture')
    monkeypatch.setattr(window,'FolderScan',denied)
    assert window.BoraWindow.open_folder(host,tmp_path) is False
    assert host.queue is queue and queue.current=='original'
    assert host._folder_scan is None and host._queue_changed.called


@pytest.mark.parametrize('guard',['chat','editor'])
def test_file_transition_guard_keeps_current_selection(tmp_path,guard):
    from unittest.mock import Mock
    from bora.window import BoraWindow
    video=tmp_path/'video.mp4';video.touch()
    queue=Queue();queue.add(items('original'));queue.current='original'
    editor=SimpleNamespace(doc=SimpleNamespace(dirty=True),present=Mock()) if guard=='editor' else None
    host=SimpleNamespace(queue=queue,_clip_window=None,_editor=editor,
        _notes=SimpleNamespace(prepare_leave=Mock(return_value=True)),
        _confirm_discard_edit=Mock(return_value=True),
        _chat=SimpleNamespace(prepare_leave=Mock(return_value=False)),
        _study=SimpleNamespace(set_visible=Mock()),toast=Mock())
    assert not BoraWindow.open_path(host,video,_queued=True)
    assert host.queue is queue and queue.current=='original'


def test_open_shortcuts_follow_file_and_folder_convention():
    from unittest.mock import Mock
    from gi.repository import Gdk
    from bora.window import BoraWindow
    host=SimpleNamespace(_typing=lambda:False,choose_file=Mock(),choose_folder=Mock())
    ctrl=Gdk.ModifierType.CONTROL_MASK
    assert BoraWindow._on_key(host,None,Gdk.KEY_o,0,ctrl)
    host.choose_file.assert_called_once();host.choose_folder.assert_not_called()
    assert BoraWindow._on_key(host,None,Gdk.KEY_O,0,ctrl|Gdk.ModifierType.SHIFT_MASK)
    host.choose_folder.assert_called_once()


@pytest.mark.parametrize('append',[False,True])
def test_folder_chooser_starts_at_home_before_show(tmp_path,monkeypatch,append):
    from unittest.mock import Mock
    from bora import window
    from gi.repository import Gio,Gtk
    calls=[]
    class Chooser:
        def __init__(self,**kwargs):self.callback=None;calls.append(('create',kwargs['action']))
        def connect(self,name,callback):self.callback=callback
        def set_current_folder(self,file):calls.append(('folder',file.get_path()));return True
        def show(self):calls.append(('show',))
        def destroy(self):calls.append(('destroy',))
        def get_file(self):return Gio.File.new_for_path(str(tmp_path/'selected'))
    monkeypatch.setattr(window.Gtk,'FileChooserNative',Chooser)
    home=str(tmp_path/'home');monkeypatch.setattr(window.GLib,'get_home_dir',lambda:home)
    host=SimpleNamespace(_folder_chooser=None,open_folder=Mock(),toast=Mock())
    window.BoraWindow.choose_folder(host,append=append)
    assert calls[:3]==[('create',Gtk.FileChooserAction.SELECT_FOLDER),('folder',home),('show',)]
    chooser=host._folder_chooser
    chooser.callback(chooser,Gtk.ResponseType.ACCEPT)
    host.open_folder.assert_called_once_with(str(tmp_path/'selected'),append=append)
    assert host._folder_chooser is None


@pytest.mark.parametrize('failure',['false','error'])
def test_home_chooser_setup_failure_is_visible_and_keeps_queue(monkeypatch,failure):
    from unittest.mock import Mock
    from bora import window
    calls=[]
    class Chooser:
        def __init__(self,**kwargs):pass
        def connect(self,*args):pass
        def set_current_folder(self,file):
            if failure=='error':raise window.GLib.Error('fixture')
            return False
        def show(self):calls.append('show')
        def destroy(self):calls.append('destroy')
    monkeypatch.setattr(window.Gtk,'FileChooserNative',Chooser)
    original=items('original')
    host=SimpleNamespace(_folder_chooser=None,open_folder=Mock(),toast=Mock(),queue=original)
    window.BoraWindow.choose_folder(host)
    assert calls==['destroy'] and host.queue is original and host._folder_chooser is None
    host.open_folder.assert_not_called();host.toast.assert_called_once()


def test_folder_chooser_synchronous_cancel_does_not_retain_closed_dialog(monkeypatch):
    from unittest.mock import Mock
    from bora import window
    from gi.repository import Gtk
    class Chooser:
        def __init__(self,**kwargs):pass
        def connect(self,name,callback):self.callback=callback
        def set_current_folder(self,file):return True
        def show(self):self.callback(self,Gtk.ResponseType.CANCEL)
        def destroy(self):pass
    monkeypatch.setattr(window.Gtk,'FileChooserNative',Chooser)
    host=SimpleNamespace(_folder_chooser=None,open_folder=Mock(),toast=Mock())
    window.BoraWindow.choose_folder(host)
    assert host._folder_chooser is None
    host.open_folder.assert_not_called()
