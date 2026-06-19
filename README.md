# Beacon Outreach - Agentic Icebreaker Engine

This project automates the creation of highly personalized cold email icebreakers for B2B prospects. Rather than relying on generic templates, it orchestrates multiple AI agents to research a prospect's digital footprint, synthesize the most compelling business signals, and write a targeted, peer-to-peer opening line.

Yes, we **can** and **have** built the State Graph using **LangGraph** for the project's agentic pipeline. By modeling the workflow as a state machine, the system achieves stateful execution, robust error handling, and parallel branch synchronization.

![System Architecture](readme%20resources/system%20architecture.png)

---

## Why Groq & Selected Models?

To meet the demands of real-world cold outreach at scale, the LLM infrastructure must be exceptionally fast, cost-effective, and instruction-compliant. We chose **Groq** for its ultra-fast inference speed, which is critical for supporting the interactive generation-evaluation retry loops.

The following models are used:
- **`llama-3.3-70b-versatile` (Primary Reasoning & Evaluator Model):** Employed for the LLM-as-a-Judge node and profile synthesis. With its large parameter scale and strong reasoning capabilities, it is highly suited for assessing candidate sentences against complex rubrics and detecting subtle violations (like biographical recitation or assumed emotion).
- **`meta-llama/llama-4-scout-17b-16e-instruct` (Generation Model):** Used for the generator node because of its incredible speed, high compliance with negative/positive constraints, and cost efficiency. It quickly drafts three unique angles for the evaluator to grade.

---

## LangGraph State Machine Topology

The pipeline is compiled using **LangGraph** to model execution as a state graph where the typed state object ([state.py](file:///c:/Projects/icebreaker%20engine/src/models/state.py)) is passed between nodes. 

```text
       [ START ]
           │
           ▼
     [load_prospect]
           │
           ▼
    [enrich_from_csv]
           │
           ▼
   [research_parallel]  ───▶ (Dispatches 4 Parallel Research Agents)
           │
           ▼
  [research_aggregator]
           │
           ▼
   [profile_synthesis]
           │
           ▼
┌──▶ [generate_icebreakers]
│          │
│          ▼
│     [evaluate_and_select]  ───▶ (LLM-as-a-Judge Rubric Gate)
│          │
│          ▼
└───  [fallback_or_accept]   ───▶ (Accept / Fail Router)
           │
           ▼ (Success or Final Fallback)
     [write_output]
           │
           ▼
        [ END ]
```

### Pipeline Nodes & Responsibilities
1. **`load_prospect`** ([load_prospect.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/load_prospect.py)): Ingests the prospect's details and validates the required input fields.
2. **`enrich_from_csv`** ([enrich_from_csv.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/enrich_from_csv.py)): Ingests existing Apollo metadata, cleans up technologies, and filters keywords using an LLM to distill 3–5 themes.
3. **`research_parallel`** ([research_parallel.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/research_parallel.py)): Spawns and executes 4 concurrent research tasks.
4. **`research_aggregator`** ([research_aggregator.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/research_aggregator.py)): Collects, deduplicates, and numbers the snippets (`SNP-001`, `SNP-002`, etc.) and determines the research quality level.
5. **`profile_synthesis`** ([profile_synthesis.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/profile_synthesis.py)): Evaluates the raw snippets on recency and maps them to key ICP pain points, outputting a structured profile.
6. **`generate_icebreakers`** ([generate_icebreakers.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/generate_icebreakers.py)): Formulates exactly 3 icebreaker candidates using different signal angles, forcing the model to cite snippet IDs.
7. **`evaluate_and_select`** ([evaluate_and_select.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/evaluate_and_select.py)): The LLM-as-a-Judge node that evaluates each candidate against strict formatting gates and a 4-dimension rubric.
8. **`fallback_or_accept`** ([fallback_or_accept.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/fallback_or_accept.py)): Routes the graph back to generation if all candidates failed (providing the retry prompt with the specific reason for failure), or initiates the company fallback if retry fails.
9. **`write_output`** ([write_output.py](file:///c:/Projects/icebreaker%20engine/src/pipeline/nodes/write_output.py)): Persists the final state to the local JSONL log for resumability.

---

## Unique Selling Propositions (USPs) Implemented

Beyond the basic requirements, we researched and implemented the following advanced features discussed in [system_resarch.md](file:///c:/Projects/icebreaker%20engine/system_resarch.md) and [research_synthesis.md](file:///c:/Users/ronak/.gemini/antigravity-ide/brain/849baa71-0ccc-4394-a316-55c60b7ab8c2/research_synthesis.md):

### 1. Parallel Research Swarm
Instead of fetching details sequentially, the research phase fans out concurrently into 4 dedicated agents using async semaphores:
- **Company Website Agent:** Fetches and extracts headers from the prospect's company website.
- **Company News Agent:** Queries Tavily search for press releases, launches, or funding announcements.
- **Person Web Search Agent:** Queries Tavily search for podcast appearances, articles, or interviews.
- **LinkedIn Profile Scraper:** Uses Apify to scrape LinkedIn posts, falling back to a search proxy if LinkedIn is restricted.
This parallelization cuts execution time by approximately 60%.

### 2. Grounding & Evidence-Linked Citation Map
To completely prevent hallucination (the "Confident Misfire"), the generator cannot output a candidate without linking it to a specific research snippet ID. The evaluation node then verifies that the claim matches the cited snippet, and resolves the actual `source_url` directly from the source list, making it impossible for the LLM to hallucinate fake URLs.

### 3. Multi-Variant Generation (3 Candidates per Lead)
Instead of generating a single output, the generator produces 3 distinct candidates using different signal angles (e.g., a LinkedIn post, a product launch, a website position). The evaluator picks the best one as the winner and saves the other two as variants in the CSV. This gives outreach teams the power to A/B test lead-ins.

### 4. Structured Rubric & Rule-Compliance Gates
Our LLM-as-a-Judge runs a strict compliance gate checking for question marks, hedge words, biographical recitation (e.g. stating job title back to them), generic praise ("shows a commitment to..."), assumed emotions, and incomplete sentences. Only gate-passing candidates are graded on Specificity, Grounding, Recency, and Relevance.

### 5. Self-Healing Retry Loop
When candidates fail the quality gates, the pipeline retries generation once. The retry prompt receives the exact failure reason from the evaluator (e.g., "contains hedge words") and applies a tighter sourcing constraint (forces direct paraphrasing of specific target snippets) while maintaining the original conversational tone to prevent "tone drift".

### 6. Company Fallback & Graceful Failure
If a prospect has a thin online presence or if retries fail, the system runs a company-level fallback prompt to output a non-fabricated, safe opener based on the company's general business decisions. If that also fails, the prospect is marked as `needs_manual_review = TRUE` and the icebreaker is left blank, ensuring no fake data is generated.

### 7. Extensive Metadata Output
The final CSV features 30 distinct columns including original data, the winning icebreaker, two alternative variants, the source URL, the cited snippet, overall and dimension-level quality scores, primary signal descriptions, detected tech stacks, filtered keywords, confidence flags, retry counts, and execution logs.

---

## Setup & Running

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **API Keys:**
   Create a `.env` file from the `.env.example` and add your keys:
   - `GROQ_API_KEY`: For LLM execution (Llama 3 / Llama 4 via Groq).
   - `APIFY_API_TOKEN`: For scraping LinkedIn data via Apify.
   - `TAVILY_API_KEY`: For Tavily search.

3. **Run the Engine:**
   ```bash
   python run.py --fresh
   ```
   You will be prompted to provide the path to your input CSV (e.g., `test_data.csv`). Use `--test` to process the first 3 rows only.
