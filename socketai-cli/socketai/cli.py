"""Main CLI: `socketai` interactive, plus subcommands."""
import sys
import time
from typing import Optional
import typer
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from rich.live import Live
from rich.spinner import Spinner

from socketai import config as cfg_mod
from socketai import ui, face, stack
from socketai.client import Gateway
from socketai.config import CONFIG_DIR

app = typer.Typer(invoke_without_command=True, add_completion=False,
                  help="SocketAI — networking copilot")


def _ensure_stack(cfg) -> bool:
    """If gateway not reachable, optionally bring up docker stack."""
    gw = Gateway(cfg["gateway"])
    if gw.health(): return True
    if not cfg.get("auto_start_stack", True):
        ui.console.print(f"[yellow]gateway not reachable at {cfg['gateway']}[/]")
        return False
    if not stack.docker_available():
        ui.console.print("[red]docker not found in PATH. Install Docker Desktop or engine.[/]")
        return False
    compose_path = stack.find_compose_file(cfg.get("stack_dir") or None)
    if not compose_path:
        ui.console.print("[yellow]no docker-compose.yml found nearby.[/] "
                         "Run `socketai config --stack-dir /path/to/socketai` once.")
        return False
    ui.console.print(f"[cyan]starting SocketAI stack from {compose_path}…[/]")
    rc = stack.stack_up(compose_path)
    if rc != 0:
        ui.console.print("[red]docker compose up failed[/]"); return False
    # Wait for gateway
    for _ in range(60):
        if gw.health(): ui.console.print("[green]stack ready.[/]"); return True
        time.sleep(1)
    ui.console.print("[red]gateway didn't come up in 60s[/]"); return False


def _chat_turn(gw: Gateway, sid: Optional[str], user: str, text: str) -> Optional[str]:
    img = face.snap()
    ok, _ = face.verify(img, user)
    if not ok:
        ui.console.print("[red]face verification failed[/]"); return sid
    with Live(Spinner("dots", text="[cyan]thinking…[/]"), console=ui.console, refresh_per_second=10):
        try:
            data = gw.chat(sid, user, text)
        except Exception as e:
            ui.console.print(f"[red]error:[/] {e}"); return sid
    ui.render_assistant(data["reply"], data["route"])
    ui.render_footer(data["route"], data.get("tool_calls"), data.get("usage"))
    cfg_mod.set_last_session(data["session_id"])
    return data["session_id"]


def _interactive(sid: Optional[str], cfg: dict):
    if not _ensure_stack(cfg): return
    gw = Gateway(cfg["gateway"])
    ui.banner()
    if sid:
        ui.console.print(f"[green]resumed session[/] {sid[:8]}")
        try:
            data = gw.get_session(sid)
            recent = data["messages"][-6:]
            if recent:
                ui.console.print(f"[dim]…last {len(recent)} messages…[/]")
                ui.render_history(recent)
        except Exception: pass

    history_file = str(CONFIG_DIR / "input_history")
    psession = PromptSession(history=FileHistory(history_file),
                             auto_suggest=AutoSuggestFromHistory())
    while True:
        try:
            text = psession.prompt("you ▸ ").strip()
        except (KeyboardInterrupt, EOFError):
            ui.console.print("[dim]bye.[/]"); break
        if not text: continue
        if text in (":q", "/exit", "/quit"): break
        if text in (":n", "/new"):
            sid = None; cfg_mod.set_last_session(None)
            ui.console.print("[dim]new session.[/]"); continue
        if text in (":s", "/sessions"):
            try: ui.sessions_table(gw.list_sessions(cfg["user"]))
            except Exception as e: ui.console.print(f"[red]{e}[/]")
            continue
        if text.startswith(":r") or text.startswith("/resume"):
            try:
                sessions = gw.list_sessions(cfg["user"])
            except Exception as e: ui.console.print(f"[red]{e}[/]"); continue
            ui.sessions_table(sessions)
            try:
                pick = psession.prompt("# ").strip()
                idx = int(pick) - 1
                if 0 <= idx < len(sessions):
                    sid = sessions[idx]["session_id"]
                    cfg_mod.set_last_session(sid)
                    full = gw.get_session(sid)
                    ui.console.print(f"[green]resumed[/] {sid[:8]} — "
                                     f"[dim]{full['session']['title']}[/]")
                    ui.render_history(full["messages"][-10:])
            except Exception as e: ui.console.print(f"[red]{e}[/]")
            continue
        if text.startswith(":h") or text.startswith("/history"):
            target = sid
            parts = text.split()
            if len(parts) > 1 and parts[1].isdigit():
                sl = gw.list_sessions(cfg["user"])
                target = sl[int(parts[1]) - 1]["session_id"]
            if not target: ui.console.print("[yellow]no session active[/]"); continue
            data = gw.get_session(target)
            ui.console.print(f"[bold]{data['session']['title']}[/]")
            ui.render_history(data["messages"]); continue
        if text.startswith(":d") or text.startswith("/delete"):
            if sid:
                gw.delete_session(sid)
                ui.console.print(f"[red]deleted[/] {sid[:8]}")
                sid = None; cfg_mod.set_last_session(None)
            continue
        sid = _chat_turn(gw, sid, cfg["user"], text)


# ---------------- Subcommands ----------------
@app.callback()
def root(ctx: typer.Context,
         resume: Optional[str] = typer.Option(None, "--resume", "-r",
                                              help="Resume specific session id"),
         new: bool = typer.Option(False, "--new", "-n", help="Start a new session")):
    """SocketAI — running with no subcommand opens interactive chat."""
    if ctx.invoked_subcommand is not None: return
    cfg = cfg_mod.load()
    sid: Optional[str] = None
    if resume: sid = resume
    elif not new: sid = cfg_mod.get_last_session()
    _interactive(sid, cfg)


@app.command()
def chat(message: str = typer.Argument(..., help="Single message; one-shot mode."),
         session: Optional[str] = typer.Option(None, "--session", "-s")):
    """One-shot chat (non-interactive)."""
    cfg = cfg_mod.load()
    if not _ensure_stack(cfg): sys.exit(1)
    gw = Gateway(cfg["gateway"])
    sid = session or cfg_mod.get_last_session()
    sid = _chat_turn(gw, sid, cfg["user"], message)


@app.command()
def sessions():
    """List sessions."""
    cfg = cfg_mod.load()
    if not _ensure_stack(cfg): sys.exit(1)
    gw = Gateway(cfg["gateway"])
    ui.sessions_table(gw.list_sessions(cfg["user"]))


@app.command()
def resume(session_id: str = typer.Argument(...)):
    """Resume an interactive chat at a given session."""
    cfg = cfg_mod.load()
    _interactive(session_id, cfg)


@app.command()
def history(session_id: str = typer.Argument(...)):
    """Print full history of one session."""
    cfg = cfg_mod.load()
    if not _ensure_stack(cfg): sys.exit(1)
    gw = Gateway(cfg["gateway"])
    data = gw.get_session(session_id)
    ui.console.print(f"[bold]{data['session']['title']}[/]")
    ui.render_history(data["messages"])


@app.command()
def start():
    """Bring up the docker stack."""
    cfg = cfg_mod.load()
    p = stack.find_compose_file(cfg.get("stack_dir") or None)
    if not p: ui.console.print("[red]no compose file found[/]"); sys.exit(1)
    sys.exit(stack.stack_up(p))


@app.command()
def stop():
    """Stop the docker stack."""
    cfg = cfg_mod.load()
    p = stack.find_compose_file(cfg.get("stack_dir") or None)
    if not p: ui.console.print("[red]no compose file found[/]"); sys.exit(1)
    sys.exit(stack.stack_down(p))


@app.command()
def status():
    """Show stack status."""
    cfg = cfg_mod.load()
    p = stack.find_compose_file(cfg.get("stack_dir") or None)
    if not p: ui.console.print("[red]no compose file found[/]"); sys.exit(1)
    sys.exit(stack.stack_status(p))


@app.command()
def logs(service: Optional[str] = typer.Argument(None)):
    """Tail logs."""
    cfg = cfg_mod.load()
    p = stack.find_compose_file(cfg.get("stack_dir") or None)
    if not p: ui.console.print("[red]no compose file found[/]"); sys.exit(1)
    sys.exit(stack.stack_logs(p, follow=True, service=service))


@app.command(name="config")
def config_cmd(
    show: bool = typer.Option(False, "--show"),
    gateway: Optional[str] = typer.Option(None, "--gateway"),
    user: Optional[str] = typer.Option(None, "--user"),
    stack_dir: Optional[str] = typer.Option(None, "--stack-dir"),
    auto_start: Optional[bool] = typer.Option(None, "--auto-start/--no-auto-start"),
):
    """Show or update CLI config."""
    cfg = cfg_mod.load()
    if gateway: cfg["gateway"] = gateway
    if user: cfg["user"] = user
    if stack_dir: cfg["stack_dir"] = stack_dir
    if auto_start is not None: cfg["auto_start_stack"] = auto_start
    cfg_mod.save(cfg)
    if show or not any([gateway, user, stack_dir, auto_start is not None]):
        import json; ui.console.print(json.dumps(cfg, indent=2))