from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

def banner():
    console.print(Panel.fit(
        "[bold cyan]SocketAI[/] [dim]v2[/] — your networking copilot\n"
        "[dim]:n new   :s sessions   :r resume   :h history   :d delete   :q quit[/]",
        border_style="cyan"))

def render_assistant(reply: str, route: str):
    console.print(Panel(Markdown(reply), border_style="magenta",
                        title=f"socketai · {route}", title_align="left"))

def render_user(text: str):
    console.print(Text("you ▸ ", style="bold green") + Text(text))

def render_footer(route: str, tools, usage):
    in_t = (usage or {}).get("input_tokens", 0)
    out_t = (usage or {}).get("output_tokens", 0)
    console.print(f"[dim]route={route} · tools={tools or '—'} · "
                  f"tokens in={in_t} out={out_t} total={in_t+out_t}[/]")

def sessions_table(sessions):
    t = Table(title="Sessions", show_lines=False)
    t.add_column("#", style="cyan", width=3)
    t.add_column("ID", style="dim", width=10)
    t.add_column("Title", overflow="fold")
    t.add_column("Msgs", justify="right", width=6)
    t.add_column("Updated", style="dim", width=20)
    for i, s in enumerate(sessions, 1):
        t.add_row(str(i), s["session_id"][:8], s["title"],
                  str(s.get("message_count", 0)), s["updated_at"][:19])
    console.print(t)

def render_history(messages):
    for m in messages:
        if m["role"] == "user": render_user(m["content"])
        else: console.print(Panel(Markdown(m["content"]), border_style="magenta",
                                  title="socketai", title_align="left"))