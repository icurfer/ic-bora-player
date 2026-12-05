#!/usr/bin/env python3
"""폴더 선택·목록 조작·실제 EOF 및 메모 보호. 네트워크만 모의다."""
import ctypes,os,subprocess,sys,tempfile,time
import faulthandler
faulthandler.dump_traceback_later(240, repeat=False)
from pathlib import Path
if os.environ.get('BORA_VERIFY_INSTALLED')!='1':
    sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'src'))
assert os.environ.get('BORA_TEST_ISOLATED_X11')=='1'
# CI 로그를 열 수 없어도 실패 위치와 실측값은 Checks API에 남긴다.
def report_failure(kind, value, tb):
    sys.__excepthook__(kind, value, tb)
    try:
        from PIL import ImageGrab
        shots=Path(os.environ.get('BORA_REVIEW_SHOTS','/tmp/bora-playlist-shots'))
        shots.mkdir(parents=True,exist_ok=True)
        ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(shots/'failure.png')
    except Exception:
        pass
    if os.environ.get('GITHUB_ACTIONS')=='true':
        import traceback
        from bora.log import redact
        message=redact(''.join(traceback.format_exception(kind,value,tb))[-6000:])
        message=message.replace('%','%25').replace('\r','%0D').replace('\n','%0A')
        print('::error::'+message,flush=True)
sys.excepthook=report_failure

with tempfile.TemporaryDirectory(prefix='bora-network-ui-') as directory:
    root=Path(directory)
    for name in ('CONFIG','CACHE','DATA'):os.environ[f'XDG_{name}_HOME']=str(root/name)
    os.environ['GSETTINGS_BACKEND']='memory'
    os.environ['ADW_DISABLE_PORTAL']='1'
    os.environ['GTK_USE_PORTAL']='0'
    os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path='+str(root/'no-session-bus')
    import gi
    gi.require_version('Adw','1');gi.require_version('Gtk','4.0');gi.require_version('GdkX11','4.0')
    from gi.repository import Adw,GdkX11,Gio,GLib,Gtk
    from PIL import ImageGrab
    from bora.network import ServerStore
    from bora.network_window import NetworkWindow
    from bora.window import BoraWindow
    Adw.init();app=Adw.Application(application_id='com.icurfer.Bora.NetworkTest',flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None);owner=BoraWindow(app);owner.present()
    video=root/'한글 영상.mp4'
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i',
                    'color=c=blue:s=320x180:d=30','-c:v','mpeg4','-y',str(video)],check=True)
    import shutil
    second=root/'다음 영상.mp4';shutil.copyfile(video,second)
    x=ctypes.CDLL('libX11.so.6');xt=ctypes.CDLL('libXtst.so.6')
    x.XOpenDisplay.restype=ctypes.c_void_p
    x.XSetInputFocus.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
    x.XStringToKeysym.argtypes=[ctypes.c_char_p];x.XStringToKeysym.restype=ctypes.c_ulong
    x.XKeysymToKeycode.argtypes=[ctypes.c_void_p,ctypes.c_ulong];x.XKeysymToKeycode.restype=ctypes.c_uint
    x.XSync.argtypes=[ctypes.c_void_p,ctypes.c_int];x.XCloseDisplay.argtypes=[ctypes.c_void_p]
    xt.XTestFakeKeyEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
    display=x.XOpenDisplay(None);assert display
    def pump(seconds=.2):
        end=time.monotonic()+seconds;context=GLib.MainContext.default()
        while time.monotonic()<end:context.iteration(False);time.sleep(.005)
    def press(widget,key='Return',delay=.2,focus=True):
        if focus:
            assert widget.grab_focus()
            pump(.02)
            x.XSetInputFocus(display,GdkX11.X11Surface.get_xid(widget.get_root().get_surface()),2,0)
            x.XSync(display,False);pump(.08) # 닫힌 팝업의 FocusOut/새 창 FocusIn을 먼저 처리한다.
        code=x.XKeysymToKeycode(display,x.XStringToKeysym(key.encode()))
        assert xt.XTestFakeKeyEvent(display,code,1,0);assert xt.XTestFakeKeyEvent(display,code,0,0)
        x.XSync(display,False);pump(delay)
    def until(condition,seconds=3):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if condition():return True
            pump(.01)
        return bool(condition())
    def click(widget):
        native=widget.get_root()
        ok,bounds=widget.compute_bounds(native);assert ok
        x.XDefaultRootWindow.argtypes=[ctypes.c_void_p];x.XDefaultRootWindow.restype=ctypes.c_ulong
        x.XTranslateCoordinates.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,
            ctypes.c_int,ctypes.c_int,ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_ulong)]
        left,top,child=ctypes.c_int(),ctypes.c_int(),ctypes.c_ulong()
        assert x.XTranslateCoordinates(display,GdkX11.X11Surface.get_xid(native.get_surface()),
            x.XDefaultRootWindow(display),0,0,ctypes.byref(left),ctypes.byref(top),ctypes.byref(child))
        xt.XTestFakeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
        xt.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
        assert xt.XTestFakeMotionEvent(display,-1,left.value+int(bounds.get_x()+bounds.get_width()/2),
            top.value+int(bounds.get_y()+bounds.get_height()/2),0)
        assert xt.XTestFakeButtonEvent(display,1,1,0);assert xt.XTestFakeButtonEvent(display,1,0,0)
        x.XSync(display,False);pump(.2)
    from unittest.mock import patch
    chooser_home=root/'chooser-home';chooser_home.mkdir()
    home_override=patch('bora.window.GLib.get_home_dir',return_value=str(chooser_home))
    home_override.start()
    from bora.playlist import FolderScan
    from bora.network import ServerStore
    from bora import network as identities
    import shutil
    shots=Path(os.environ.get('BORA_REVIEW_SHOTS','/tmp/bora-playlist-shots'))
    shots.mkdir(parents=True,exist_ok=True)
    folder=root/'lectures';folder.mkdir()
    for i in range(25,0,-1):os.link(video,folder/f'lesson{i}.mp4')
    (folder/'notes.md').touch();(folder/'subtitle.srt').touch()
    (folder/'nested').mkdir();os.link(video,folder/'nested'/'hidden.mp4')
    def pick_folder(button,path):
        press(button)
        assert until(lambda:any(isinstance(w,Gtk.FileChooserDialog) and w.get_mapped() for w in Gtk.Window.list_toplevels()))
        dialog=next(w for w in Gtk.Window.list_toplevels() if isinstance(w,Gtk.FileChooserDialog) and w.get_mapped())
        # 홈 시작은 보라가 지정한다. 이전 선택 위치가 사라져도 이 값은 홈이다.
        home=Gio.File.new_for_path(GLib.get_home_dir())
        assert until(lambda:dialog.get_current_folder() is not None and dialog.get_current_folder().equal(home))
        # 파일 선택기 모델에 시험 폴더를 선택한 뒤 확정은 실제 키로 실행한다.
        # GTK 자동완성/로케일 입력기는 이 시나리오의 검증 범위가 아니다.
        dialog.set_file(Gio.File.new_for_path(str(path)))
        assert until(lambda:dialog.get_file() is not None and dialog.get_file().get_path()==str(path))
        accept=dialog.get_widget_for_response(Gtk.ResponseType.ACCEPT)
        if owner._folder_chooser is not None:press(accept)
        assert until(lambda:owner._folder_chooser is None)
        assert until(lambda:owner._folder_scan is None)
    press(owner._playlist_button)
    picker=owner._playlist_window
    pick_folder(picker.folder,folder)
    assert len(owner.queue.items)==25 and owner.queue.index==0, (len(owner.queue.items),owner.queue.index,owner.current_path,picker.status.get_text(),[i.path.name for i in owner.queue.items])
    assert [i.path.name for i in owner.queue.items]==[f'lesson{i}.mp4' for i in range(1,26)]
    assert until(lambda:not owner.player.loading and (owner.player.duration or 0)>0)
    assert not owner.player.paused and owner.player.speed==1
    assert not owner.queue.continuous
    ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(shots/'folder-open.png')
    vanished=root/'vanished';vanished.mkdir()
    pick_folder(picker.append_folder,vanished)
    vanished.rmdir()
    current=owner.queue.current
    pick_folder(picker.append_folder,folder)
    assert len(owner.queue.items)==25 and owner.queue.current==current
    extra=root/'extra';extra.mkdir();os.link(video,extra/'extra1.mp4')
    pick_folder(picker.append_folder,extra)
    assert len(owner.queue.items)==26 and owner.queue.current==current
    # 현재 항목은 안정적인 키로 추적하며 순서 이동/삭제는 파일을 지우지 않는다.
    row=picker.rows.get_first_child().get_child()
    press(row.get_first_child().get_next_sibling().get_next_sibling()) # 아래로
    assert owner.queue.index==1
    row=picker.rows.get_first_child().get_child()
    press(row.get_last_child())
    assert len(owner.queue.items)==25 and owner.queue.index==0
    assert (folder/'lesson2.mp4').exists()
    owner.toggle_notes(True)
    press(owner._notes._view,'x',.03)
    before=owner._notes._text();old=owner.current_path
    press(picker.next)
    assert until(lambda:owner.current_path!=old and not owner.player.loading)
    assert old.with_suffix('.md').read_text()==before+'\n'
    assert owner._chat._path==owner.current_path and owner.player.speed==1
    # 입력 중 N/B는 메모에 들어가며 재생 단축키로 새지 않는다.
    current=owner.queue.current
    press(owner._notes._view,'n',.03)
    assert owner.queue.current==current and owner._notes._text().endswith('n')
    press(owner._video,'n',.1)
    assert owner.queue.current!=current
    press(picker.previous)
    assert owner.queue.current==current
    # 저장 실패는 선택과 원래 목록을 보존한다.
    owner._notes._buffer.insert(owner._notes._buffer.get_end_iter(),'unsaved')
    saved=owner._notes.doc.save
    def denied():raise OSError('save failure fixture')
    owner._notes.doc.save=denied
    current=owner.queue.current
    press(picker.next)
    assert owner.queue.current==current and owner._notes.doc.dirty
    owner._notes.doc.save=saved;owner._notes.save()
    # 연속 재생 기본 끔, 명시 선택 뒤 실제 EOF에서만 이동한다.
    press(picker.continuous,'space')
    assert owner.queue.continuous
    press(owner._video,'s',.1)
    stopped=owner.queue.current;pump(.5)
    assert owner.player.paused and owner.queue.current==stopped
    press(owner._video,'space',.1)
    owner.player.set_loop(0,.5)
    pump(.7);assert owner.queue.current==stopped
    owner.player.clear_loop()
    assert until(lambda:(owner.player.duration or 0)>0)
    owner.player.seek_absolute(owner.player.duration-.2)
    assert until(lambda:owner.queue.current!=stopped,4)
    assert until(lambda:not owner.player.loading)
    assert not owner.player.paused and owner.player.speed==1
    # EOF 때 저장 거부는 한번만 처리하고 선택을 유지한다.
    owner._notes._buffer.insert(owner._notes._buffer.get_end_iter(),'blocked EOF')
    saved=owner._notes.doc.save;calls=[]
    def denied_eof():calls.append(1);raise OSError('EOF save failure fixture')
    owner._notes.doc.save=denied_eof
    stopped=owner.queue.current
    owner.player.seek_absolute(owner.player.duration-.2)
    assert until(lambda:owner.player.eof_reached,4);pump(.7)
    assert owner.queue.current==stopped and len(calls)==1
    pump(.6);assert len(calls)==1
    owner._notes.doc.save=saved;owner._notes.save()
    press(picker.next)
    assert until(lambda:owner.queue.current!=stopped and not owner.player.loading)
    # 파일 전환으로 늦은 폴더 결과가 현재 목록을 덮지 않는다.
    pending=[]
    class Delayed:
        def __init__(self,*args):pending.append(args[-1])
        def stop(self):pass
    before=list(owner.queue.items)
    with patch('bora.window.FolderScan',Delayed):
        owner.open_folder(extra)
        owner.open_path(video)
        expected=list(owner.queue.items)
        pending[-1](before,'')
        assert owner.queue.items==expected
        owner.open_folder(extra);request=pending[-1]
        press(picker.cancel)
        request(before,'')
        assert owner.queue.items==expected
    # 모의 NFS 응답 + 실제 로컬 읽기 경로. 서버 주소는 목록/제목에 표시하지 않는다.
    identities.remember_remote(folder,'nfs://nas.example.com/export',root=True)
    class Backend:
        def browse(self,uri,done):done((Gio.File.new_for_path(str(folder)),[]),'')
        def stop(self):pass
        def display_location(self,file):return 'nfs://nas.example.com/export'
        def read_only(self,file):return True
        def can_go_up(self,file):return False
    from bora.network_window import NetworkWindow
    remote=NetworkWindow(owner,lambda p:owner.open_path(p),backend=Backend(),
                         store=ServerStore(root/'servers'),open_folder=owner.open_network_folder)
    remote.present();remote.address.set_text('nfs://nas.example.com/export');press(remote.connect_button)
    press(remote.play_folder)
    assert until(lambda:owner._folder_scan is None and len(owner.queue.items)==25)
    assert remote.closed and owner.queue.index==0
    assert owner.queue.items[0].key.startswith('nfs://nas.example.com/export/')
    assert 'nas.example.com' not in owner._title.get_subtitle()
    assert owner._notes.doc.path.is_relative_to(root/'DATA')
    picker.set_default_size(480,580)
    assert until(lambda:picker.get_width()<=500 and picker.get_height()<=600), (picker.get_width(),picker.get_height(),picker.get_visible(),len(owner.queue.items),owner.current_path,picker.status.get_text())
    ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(shots/'narrow.png')
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK);pump(.1)
    ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(shots/'dark.png')
    # 현재 항목 삭제와 비우기는 재생을 중단하지 않는다.
    current=owner.current_path
    press(picker.rows.get_first_child().get_child().get_last_child())
    assert owner.queue.index is None and owner.current_path==current
    press(picker.clear)
    assert not owner.queue.items and owner.current_path==current and owner.player.alive
    owner.close();pump(.3)
    assert not owner.player.alive
    owner.destroy();home_override.stop();x.XCloseDisplay(display)
    control=Path('/sys/fs/cgroup'+Path('/proc/self/cgroup').read_text().strip().split('::')[1])
    print('test memory peak:',(control/'memory.peak').read_text().strip(),flush=True)
    assert 'oom_kill 0' in (control/'memory.events').read_text()
    print('playlist GUI passed: actual folder chooser/keys/25 files/order/append/dedup/notes/EOF/Stop/AB/save guard/cancel/late result/mocked NFS/narrow/dark/cleanup',flush=True)
