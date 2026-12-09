from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_documents(pages, metadata, size=900, overlap=100):
    """Split each page individually so every chunk points to a single page."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
    chunks = []
    for page in pages:
        chunk_metadata = metadata.copy()
        if "page" in page:
            chunk_metadata["page"] = page["page"]
        for text in splitter.split_text(page["text"]):
            chunks.append({
                "id": f'{metadata["document_id"]}-chunk-{len(chunks)}',
                "text": text,
                "metadata": chunk_metadata,
            })
    return chunks
