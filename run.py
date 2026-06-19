import os
import argparse
import asyncio
from dotenv import load_dotenv
load_dotenv()

from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeRemainingColumn
from rich.console import Console
from rich.table import Table

from src.config import GROQ_API_KEY, APIFY_API_TOKEN, MAX_CONCURRENCY
from src.services.tavily import tavily_client
from src.services.scraper import web_scraper
from src.io.jsonl_writer import JsonlWriter
from src.io.csv_reader import read_prospects_csv, row_to_initial_state
from src.io.csv_writer import write_output_csv
from src.pipeline.nodes.load_prospect import load_prospect
from src.pipeline.nodes.enrich_from_csv import enrich_from_csv
from src.pipeline.nodes.research_parallel import research_parallel
from src.pipeline.nodes.research_aggregator import research_aggregator
from src.pipeline.nodes.profile_synthesis import profile_synthesis
from src.pipeline.nodes.generate_icebreakers import generate_icebreakers
from src.pipeline.nodes.evaluate_and_select import evaluate_and_select
from src.pipeline.nodes.fallback_or_accept import fallback_or_accept
from src.pipeline.nodes.write_output import write_output

console = Console()


async def prerun_health_check() -> None:
    if not GROQ_API_KEY:
        raise SystemExit("GROQ_API_KEY is not set in .env")
    console.print("[green]Groq key loaded[/green]")

    if not APIFY_API_TOKEN:
        raise SystemExit("APIFY_API_TOKEN is not set in .env")
    console.print("[green]Apify token loaded[/green]")

    try:
        await tavily_client.search("test", max_results=1)
        console.print("[green]Tavily connection verified[/green]")
    except Exception as e:
        raise SystemExit(f"Tavily check failed: {e}")

    try:
        await web_scraper.fetch_company_website("https://example.com")
        console.print("[green]HTTP outbound verified[/green]")
    except Exception as e:
        raise SystemExit(f"HTTP check failed: {e}")


def get_completed_indices(jsonl_path: str) -> set[int]:
    return JsonlWriter(jsonl_path).read_completed_row_indices()


def prompt_for_input_file() -> str:
    console.print("\n[bold]Icebreaker Engine[/bold]")
    console.print("Enter the path to your input CSV file.")
    console.print("(drag and drop the file here, or type the path)\n")

    while True:
        path = input("CSV file path: ").strip().strip('"').strip("'")
        if not path:
            console.print("[red]No path entered. Try again.[/red]")
            continue
        if not os.path.isfile(path):
            console.print(f"[red]File not found: {path}[/red]")
            continue
        if not path.lower().endswith(".csv"):
            console.print("[red]File must be a .csv file.[/red]")
            continue
        return path


async def process_prospect(state: dict) -> dict:
    name = f"{state.get('first_name', '')} {state.get('last_name', '')} from {state.get('company', '')}"
    console.print(f"\n[bold blue]Processing: {name}[/bold blue]")
    
    console.print("  [cyan]>[/cyan] Loading & Enriching...")
    updates = load_prospect(state)
    state.update(updates)
    if state.get("processing_status") == "failed":
        console.print("  [red]x Failed to load prospect[/red]")
        return state

    state.update(await enrich_from_csv(state))
    
    console.print("  [cyan]>[/cyan] Triggering Research Agents (LinkedIn, Company Web, Web Search)...")
    state.update(await research_parallel(state))
    state.update(research_aggregator(state))
    
    console.print("  [cyan]>[/cyan] Synthesizing Profile...")
    state.update(await profile_synthesis(state))
    
    console.print("  [cyan]>[/cyan] Generating Icebreakers...")
    state.update(await generate_icebreakers(state))
    
    console.print("  [cyan]>[/cyan] Evaluator LLM Scoring Candidates...")
    state.update(await evaluate_and_select(state))
    state.update(await fallback_or_accept(state))

    if state.get("retry_count") == 1 and not state.get("is_acceptable"):
        console.print("  [yellow]![/yellow] Evaluator rejected initial candidates. Triggering retry generator...")
        state.update(await generate_icebreakers(state))
        console.print("  [cyan]>[/cyan] Evaluator LLM Scoring Retry Candidates...")
        state.update(await evaluate_and_select(state))
        state.update(await fallback_or_accept(state))

    write_output(state)
    
    score = state.get("quality_score_overall", 0.0)
    winner = state.get("selected_icebreaker", "")
    variants = state.get("all_variants", [])
    
    console.print(f"  [green]OK[/green] Done. Final Score: [bold]{score}[/bold]")
    console.print(f"  [bold]Winning Icebreaker:[/bold] {winner}")
    if len(variants) > 1:
        console.print(f"  [dim]Variant 2:[/dim] {variants[1]}")
    if len(variants) > 2:
        console.print(f"  [dim]Variant 3:[/dim] {variants[2]}")
        
    return state


async def run_batch(input_csv: str, output_csv: str, jsonl_path: str, fresh: bool, test_mode: bool) -> None:
    console.print("\n[bold cyan]Running pre-flight checks...[/bold cyan]")
    await prerun_health_check()
    console.print()

    raw_rows = read_prospects_csv(input_csv)
    console.print(f"Loaded [bold]{len(raw_rows)}[/bold] prospects from [bold]{input_csv}[/bold]")

    if test_mode:
        raw_rows = raw_rows[:3]
        console.print("[yellow]Test mode: processing first 3 prospects only[/yellow]")

    completed = set()
    if not fresh:
        completed = get_completed_indices(jsonl_path)
        if completed:
            console.print(f"[yellow]Resuming: skipping {len(completed)} already-completed prospects[/yellow]")
    elif os.path.exists(jsonl_path):
        os.remove(jsonl_path)

    pending_states = []
    for i, row in enumerate(raw_rows):
        idx = i + 1
        if idx not in completed:
            pending_states.append(row_to_initial_state(row, idx))

    if not pending_states:
        console.print("[green]All prospects already processed. Nothing to do.[/green]")
        return

    console.print(f"\nProcessing [bold]{len(pending_states)}[/bold] prospects...\n")

    all_final_states = []
    errors = []

    for state in pending_states:
        name = f"{state['first_name']} {state['last_name']}"
        try:
            result = await process_prospect(state)
            all_final_states.append(result)
        except Exception as e:
            errors.append((name, str(e)))
            console.print(f"  [red]x Failed with exception: {e}[/red]")

    if all_final_states:
        write_output_csv(all_final_states, output_csv)
        console.print(f"\n[green]Output written to {output_csv}[/green]")

    if errors:
        console.print(f"\n[red]{len(errors)} prospect(s) failed with exceptions:[/red]")
        for name, err in errors:
            console.print(f"  [red]{name}: {err}[/red]")

    total = len(all_final_states)
    complete_count = sum(1 for s in all_final_states if s.get("processing_status") == "complete")
    partial_count = sum(1 for s in all_final_states if s.get("processing_status") == "partial")
    failed_count = sum(1 for s in all_final_states if s.get("processing_status") == "failed")
    manual_count = sum(1 for s in all_final_states if s.get("needs_manual_review"))

    scores = [s.get("quality_score_overall", 0.0) for s in all_final_states if s.get("quality_score_overall", 0.0) > 0]
    avg_score = sum(scores) / len(scores) if scores else 0.0

    summary = Table(title="Run Summary")
    summary.add_column("Metric", style="bold")
    summary.add_column("Value", justify="right")
    summary.add_row("Total processed", str(total))
    summary.add_row("Complete", f"[green]{complete_count}[/green]")
    summary.add_row("Partial", f"[yellow]{partial_count}[/yellow]")
    summary.add_row("Failed", f"[red]{failed_count}[/red]")
    summary.add_row("Needs manual review", str(manual_count))
    summary.add_row("Avg quality score", f"{avg_score:.2f}")
    console.print()
    console.print(summary)


def main() -> None:
    parser = argparse.ArgumentParser(description="Icebreaker Engine - Personalized cold email opener generator")
    parser.add_argument("-i", "--input", default=None)
    parser.add_argument("-o", "--output", default="output/results.csv")
    parser.add_argument("-l", "--logs", default="logs/run.jsonl")
    parser.add_argument("-f", "--fresh", action="store_true")
    parser.add_argument("-t", "--test", action="store_true")
    args = parser.parse_args()

    input_csv = args.input if args.input else prompt_for_input_file()
    asyncio.run(run_batch(input_csv, args.output, args.logs, args.fresh, args.test))


if __name__ == "__main__":
    main()
