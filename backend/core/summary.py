import asyncio
import logging
from typing import Any, AsyncGenerator, Dict

from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.core.llm import load_summary_llm
from backend.core.prompts import CHUNK_SUMMARY_PROMPT, FINAL_SUMMARY_PROMPT
from backend.utils.constants import SUMMARY_CHUNK_OVERLAP, SUMMARY_CHUNK_SIZE

logger = logging.getLogger(__name__)


def _split_transcript(transcript_text: str) -> list[str]:
    """Split transcript text into bounded chunks for map-reduce summarization."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=SUMMARY_CHUNK_SIZE,
        chunk_overlap=SUMMARY_CHUNK_OVERLAP,
    )
    return splitter.split_text(transcript_text)


async def _map_chunks(chunks: list[str], llm: Any, max_concurrency: int) -> list[str]:
    """Summarize transcript chunks in parallel with bounded concurrency."""
    semaphore = asyncio.Semaphore(max_concurrency)
    map_chain = CHUNK_SUMMARY_PROMPT | llm | StrOutputParser()
    total_chunks = len(chunks)

    async def summarize_chunk(idx: int, chunk: str) -> tuple[int, str]:
        async with semaphore:
            try:
                summary = await map_chain.ainvoke(
                    {
                        "chunk": chunk,
                        "timestamp": f"Section {idx + 1}/{total_chunks}",
                    }
                )
                return idx, summary
            except Exception as e:
                logger.warning(f"Failed to summarize chunk {idx + 1}: {e}")
                return idx, chunk[:500] + "..."

    results = await asyncio.gather(*(summarize_chunk(idx, chunk) for idx, chunk in enumerate(chunks)))
    results.sort(key=lambda x: x[0])
    return [r[1] for r in results]


async def generate_summary_async(
    transcript_text: str,
    llm=None,
    max_concurrency: int = 4,
) -> str:
    """
    Generate summary using single-pass or parallel map-reduce depending on transcript size.
    Uses asyncio.gather with a semaphore to process map chunks concurrently.
    """
    if llm is None:
        llm = load_summary_llm()

    chunks = _split_transcript(transcript_text)
    if not chunks:
        return "No transcript text available to summarize."

    reduce_chain = FINAL_SUMMARY_PROMPT | llm | StrOutputParser()
    if len(chunks) == 1:
        return await reduce_chain.ainvoke({"section_summaries": chunks[0]})

    partial_summaries = await _map_chunks(chunks, llm, max_concurrency)
    return await reduce_chain.ainvoke({"section_summaries": "\n\n".join(partial_summaries)})


async def generate_summary_stream(
    transcript_text: str,
    llm=None,
    max_concurrency: int = 4,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Asynchronous generator streaming real-time status and final tokens for video summarization.
    Yields events:
      {"type": "status", "message": "..."}
      {"type": "token", "token": "..."}
      {"type": "end"}
    """
    if llm is None:
        llm = load_summary_llm()

    chunks = _split_transcript(transcript_text)
    if not chunks:
        yield {"type": "status", "message": "No transcript text found."}
        yield {"type": "end"}
        return

    reduce_chain = FINAL_SUMMARY_PROMPT | llm | StrOutputParser()
    if len(chunks) == 1:
        yield {"type": "status", "message": "Generating single-pass summary..."}
        section_input = chunks[0]
    else:
        yield {
            "type": "status",
            "message": f"Processing {len(chunks)} sections in parallel (concurrency limit: {max_concurrency})...",
        }
        partial_summaries = await _map_chunks(chunks, llm, max_concurrency)
        yield {
            "type": "status",
            "message": "Synthesizing executive overview, key topics, and takeaways...",
        }
        section_input = "\n\n".join(partial_summaries)

    async for token in reduce_chain.astream({"section_summaries": section_input}):
        if token:
            yield {"type": "token", "token": token}

    yield {"type": "end"}
