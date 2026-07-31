import sys
import requests
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, IntPrompt

console = Console()
CF_API_BASE = "https://codeforces.com/api"

def main():
    console.print("\n[bold magenta]🚀 Welcome to the CF Upsolver Wizard! 🚀[/bold magenta]")
    console.print("[dim]Press Enter to accept the default values in brackets.[/dim]\n")
    
    # 1. Take inputs interactively
    handle = Prompt.ask("[bold cyan]👤 Codeforces handle[/bold cyan]")
    count = IntPrompt.ask("[bold cyan]🔢 How many recent ATTEMPTED contests to check?[/bold cyan]", default=10)
    min_rating = IntPrompt.ask("[bold cyan]📉 Minimum problem rating[/bold cyan]", default=1600)
    max_rating = IntPrompt.ask("[bold cyan]📈 Maximum problem rating[/bold cyan]", default=2400)
    
    console.print(f"\n[bold blue]Fetching unsolved problems for {handle}...[/bold blue]\n")

    try:
        # 2. Fetch user's submissions & collect attempted contest IDs
        with console.status("[bold green]Fetching user submissions & attempted contests..."):
            user_res = requests.get(f"{CF_API_BASE}/user.status?handle={handle}").json()
            if user_res.get("status") != "OK":
                raise ValueError(f"Codeforces API error: {user_res.get('comment')}")
            
            solved_problems = set()
            attempted_contest_ids = set()

            for sub in user_res["result"]:
                if "problem" in sub and "contestId" in sub["problem"]:
                    c_id = sub["problem"]["contestId"]
                    
                    # Track solved problems regardless of how you participated
                    if sub.get("verdict") == "OK":
                        solved_problems.add(f"{c_id}-{sub['problem'].get('index')}")
                    
                    # Only mark the contest as "attempted" if you competed live or virtually
                    if "author" in sub and "participantType" in sub["author"]:
                        p_type = sub["author"]["participantType"]
                        if p_type in ["CONTESTANT", "OUT_OF_COMPETITION", "VIRTUAL"]:
                            attempted_contest_ids.add(c_id)

        if not attempted_contest_ids:
            console.print("[bold yellow]⚠️ No attempted contests found for this handle.[/bold yellow]")
            return

        # 3. Fetch finished contests AND filter by user's attempted list
        with console.status("[bold green]Filtering recent attempted contests..."):
            contest_res = requests.get(f"{CF_API_BASE}/contest.list?gym=false").json()
            if contest_res.get("status") != "OK":
                raise ValueError("Failed to fetch contest list")
            
            # Filter: MUST be finished AND present in user's attempted contest set
            attempted_finished_contests = [
                c for c in contest_res["result"] 
                if c.get("phase") == "FINISHED" and c.get("id") in attempted_contest_ids
            ][:count]

            recent_contest_ids = {c["id"] for c in attempted_finished_contests}

        if not recent_contest_ids:
            console.print("[bold yellow]⚠️ No matching finished contests found in your history.[/bold yellow]")
            return

        # 4. Fetch all problems
        with console.status("[bold green]Analyzing problemset..."):
            problemset_res = requests.get(f"{CF_API_BASE}/problemset.problems").json()
            if problemset_res.get("status") != "OK":
                raise ValueError("Failed to fetch problemset")
            
            all_problems = problemset_res["result"]["problems"]
            unsolved = []

            for prob in all_problems:
                c_id = prob.get("contestId")
                if c_id in recent_contest_ids:
                    prob_key = f"{c_id}-{prob.get('index')}"
                    rating = prob.get("rating")
                    
                    # Exclude unrated problems
                    if rating is None:
                        continue
                        
                    is_solved = prob_key in solved_problems
                    is_within_rating = min_rating <= rating <= max_rating
                        
                    if not is_solved and is_within_rating:
                        unsolved.append({
                            "contestId": c_id,
                            "index": prob.get("index"),
                            "name": prob.get("name"),
                            "rating": rating,
                            "url": f"https://codeforces.com/contest/{c_id}/problem/{prob.get('index')}"
                        })

        if not unsolved:
            console.print("[bold green]✅ You have upsolved all target problems in your recent attempted contests![/bold green]")
            return
            
        console.print(f"[bold red]🔥 Found {len(unsolved)} problems to upsolve across your last {len(recent_contest_ids)} attempted contests:[/bold red]\n")
        
        # 5. Render Table
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Contest", style="dim", width=10)
        table.add_column("Problem", justify="center")
        table.add_column("Name")
        table.add_column("Rating", justify="right", style="cyan")
        table.add_column("URL", style="blue")
        
        # Sort by contest ID descending (newest first), then by index
        unsolved.sort(key=lambda x: (-x["contestId"], x["index"]))

        for p in unsolved:
            table.add_row(
                str(p["contestId"]),
                p["index"],
                p["name"],
                str(p["rating"]),
                p["url"]
            )
            
        console.print(table)

    except requests.exceptions.RequestException as e:
        console.print(f"\n[bold red]❌ Network error while connecting to Codeforces: {e}[/bold red]")
    except ValueError as e:
        console.print(f"\n[bold red]❌ {e}[/bold red]")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n\n[bold yellow]Exited. Happy coding![/bold yellow]")
        sys.exit(0)