# AgriAI --- Project Blueprint & AI Development Instructions

> **Document purpose:** This file is the single source of truth for AI
> coding assistants and developers working on AgriAI. Read it before
> inspecting, changing, or generating project code.
>
> **Project type:** Agricultural AI assistant powered by
> Retrieval-Augmented Generation (RAG).
>
> **Working principle:** Continue from the existing DevDocs AI codebase
> and adapt it into AgriAI. Do not rebuild the project from scratch.

------------------------------------------------------------------------

## 1. Project Overview

**AgriAI** is an intelligent agricultural knowledge assistant. It allows
farmers, agricultural students, and people interested in agriculture to
ask questions in natural language and receive useful answers grounded in
a curated agricultural knowledge base.

The system uses **Retrieval-Augmented Generation (RAG)**:

1.  Agricultural reference documents and knowledge are ingested.
2.  Text is extracted, cleaned, normalized, and split into chunks.
3.  Chunks are converted into vector embeddings.
4.  Embeddings and searchable metadata are stored in a vector database.
5.  A user's question is analyzed and used to retrieve relevant
    passages.
6.  Retrieved passages are optionally reranked.
7.  A Large Language Model (LLM) generates an answer using the retrieved
    evidence.
8.  The answer includes references to the source material whenever
    available.

AgriAI must not behave like an unrestricted general chatbot. Its primary
purpose is to answer agricultural questions using relevant, traceable
knowledge and to communicate uncertainty when the evidence is
insufficient.

### Main user value

Instead of searching through many agricultural books, reports, and
documents, a user can ask a question such as:

-   Why are the leaves of my tomato plant turning yellow?
-   What soil conditions are suitable for growing a particular crop?
-   What are common symptoms of a certain plant disease?
-   What irrigation considerations apply to a crop?
-   What does a particular nutrient deficiency look like?

The system should explain possible causes and practical next steps
without presenting an uncertain diagnosis as a confirmed fact.

------------------------------------------------------------------------

## 2. Project Status and Existing Work

The project originally started as **DevDocs AI**, a
document-question-answering/RAG application. The decision is to
repurpose that existing foundation for agricultural knowledge.

### 2.1 Existing work reported as completed

The following capabilities have already been tested or reported during
development:

-   Python environment and backend project setup.
-   FastAPI application starts and responds.
-   PostgreSQL connection is working.
-   Qdrant connection/health check is working.
-   Document parser supports common formats:
    -   PDF
    -   DOCX
    -   TXT
    -   Markdown (`.md`)
-   OCR through Tesseract has been used to extract text from
    scanned/image-based PDF pages.
-   Python parser dependencies were tested, including `pypdf`,
    `python-docx`, and `python-multipart`.
-   A basic parser test was run successfully.

**Important:** These are reported milestones, not permission to assume
that every related production feature is complete. Inspect the current
repository and verify actual implementation before changing anything.

### 2.2 Planned or not yet confirmed

Do not assume these are already implemented:

-   Complete ingestion pipeline and background processing.
-   Production chunking strategy and metadata model.
-   Embedding model integration.
-   Qdrant collection configuration and vector indexing.
-   Semantic retrieval.
-   Hybrid retrieval.
-   Reranking.
-   LLM integration and prompt management.
-   End-to-end RAG chat pipeline.
-   Citation/source-grounding behavior.
-   Authentication, user roles, and chat history.
-   Final React user interface and admin interface.
-   Evaluation datasets and automated RAG evaluation.
-   Production deployment and monitoring.

### 2.3 First task for any AI coding assistant

Before writing code:

1.  Inspect the repository tree.
2.  Read the backend and frontend package/dependency files.
3.  Inspect the existing FastAPI entry point, routers, services, models,
    schemas, and configuration.
4.  Inspect database models/migrations and Qdrant setup.
5.  Inspect the existing React application, routes, components, and
    styling system.
6.  Run the existing health checks and tests where possible.
7.  Produce a short audit showing:
    -   What exists and works.
    -   What exists but is incomplete or broken.
    -   What is missing.
    -   Which files should be reused.
8.  Propose the smallest safe set of changes before implementing.

Never recreate a working component merely because its implementation
differs from a preferred tutorial.

------------------------------------------------------------------------

## 3. Technology Stack

Use the existing stack unless repository inspection reveals a concrete
reason to change it.

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                React + Vite            User interface

  Frontend language       JavaScript              Client-side application
                                                  logic

  Backend                 Python + FastAPI        REST API and
                                                  application services

  Relational database     PostgreSQL              Users, documents,
                                                  metadata,
                                                  conversations, and
                                                  application records

  Vector database         Qdrant                  Vector storage and
                                                  similarity search

  Document extraction     Existing Python parser  Extract text from
                                                  supported documents

  OCR                     Tesseract               Extract text from
                                                  scanned pages when
                                                  required

  Embeddings              To be selected          Convert text and
                                                  queries into vectors

  LLM                     To be selected          Generate grounded
                                                  natural-language
                                                  answers

  Retrieval               Qdrant + application    Find relevant
                          retrieval layer         agricultural knowledge

  Reranking               To be selected          Improve ordering of
                                                  retrieved passages
  -----------------------------------------------------------------------

### Technology selection rules

-   Do not add Docker. The project is being developed without Docker.
-   Do not add Node.js-based AI agents. Backend AI/RAG logic belongs in
    Python.
-   Use JavaScript in React unless the project owner explicitly approves
    a language change.
-   Do not introduce LangChain or LlamaIndex automatically. First assess
    whether the required pipeline can be implemented cleanly with the
    current Python stack. Add a framework only when it provides a clear
    benefit.
-   Do not choose paid APIs or services without explaining the cost and
    offering a feasible alternative where possible.
-   Keep model providers configurable so the system is not permanently
    locked to one provider.
-   Verify compatibility with the actual installed versions before
    adding dependencies.

------------------------------------------------------------------------

## 4. High-Level Architecture

``` text
                         AGRIAI
                            |
             +--------------+--------------+
             |                             |
         React UI                      FastAPI
             |                             |
       HTTP / JSON API             Application Services
                                           |
                +--------------------------+-----------------------+
                |                          |                       |
          Document Service            RAG Service             Chat Service
                |                          |                       |
        Parser / OCR / Cleaner       Retrieval Pipeline       Conversation Logic
                |                          |
          Chunking Service          Query Embedding
                |                          |
          Embedding Service        Search / Hybrid Search
                |                          |
                +------------+-------------+
                             |
                 +-----------+-----------+
                 |                       |
             PostgreSQL                Qdrant
          metadata and records      vectors and payloads
                                         |
                                      Reranker
                                         |
                                      LLM
                                         |
                                  Grounded Answer
                                         |
                              Answer + Source References
                                         |
                                      React UI
```

### Architectural boundaries

-   React must not connect directly to PostgreSQL or Qdrant.
-   All privileged operations must go through FastAPI.
-   API keys and model credentials must remain on the backend.
-   PostgreSQL is the source of truth for relational records and
    document lifecycle.
-   Qdrant stores vectors and payload metadata used for retrieval.
-   The backend must validate that retrieved chunks belong to
    active/available documents.
-   The system must preserve source identifiers so answers can be traced
    back to documents and pages.

------------------------------------------------------------------------

# PART A --- BACKEND

## 5. Backend Responsibilities

The backend is responsible for:

1.  Application configuration and health checks.
2.  Document upload and validation.
3.  Text extraction and OCR.
4.  Text cleaning and normalization.
5.  Chunking.
6.  Embedding generation.
7.  PostgreSQL persistence.
8.  Qdrant indexing and vector retrieval.
9.  Semantic and hybrid search.
10. Reranking.
11. LLM orchestration.
12. Grounded answer generation and citations.
13. Chat and conversation management.
14. Error handling, logging, and evaluation.

Keep business logic in service modules rather than putting everything in
FastAPI route handlers.

## 6. Document and Knowledge Ingestion

AgriAI needs a curated agricultural knowledge base.

### 6.1 Supported initial formats

Reuse and verify the existing parser for:

-   PDF
-   DOCX
-   TXT
-   Markdown

OCR should be available for scanned PDFs or pages without extractable
text. OCR output should be identified as OCR-derived because it can
contain recognition errors.

Do not claim support for additional formats until they are implemented
and tested.

### 6.2 Knowledge sources

Potential sources include:

-   Agricultural research publications.
-   University and extension-service guides.
-   Government agricultural publications.
-   Crop production manuals.
-   Plant pathology references.
-   Soil and irrigation references.
-   Verified agricultural datasets.

Source quality matters. Prefer authoritative, identifiable sources.
Store the source title, publisher/organization, publication date when
available, original URL or reference, language, and ingestion date.

Do not silently treat unverified user uploads as authoritative
scientific guidance.

### 6.3 Ingestion pipeline

Recommended flow:

``` text
Upload
  -> Validate file and size
  -> Store original file / document record
  -> Extract text
  -> OCR if needed
  -> Normalize and clean text
  -> Detect language
  -> Extract document metadata
  -> Split into chunks
  -> Generate embeddings
  -> Save document/chunk metadata in PostgreSQL
  -> Upsert vectors and payloads into Qdrant
  -> Mark document as indexed
```

The document must not be marked as successfully indexed until all
required indexing steps have succeeded.

### 6.4 Ingestion reliability

-   Use explicit processing states, such as `uploaded`, `processing`,
    `indexed`, and `failed`.
-   Store a useful failure reason.
-   Avoid duplicate indexing when the same file is uploaded again. Use a
    content hash or another reliable deduplication strategy.
-   Make retries safe and idempotent.
-   Do not leave orphaned Qdrant points if a document is deleted or
    reprocessed.
-   Keep the original document reference and extraction metadata.
-   For large files, avoid blocking an HTTP request for the entire
    processing operation. Use a background task or job mechanism
    appropriate to the current project; do not add a large queue system
    without need.

## 7. Text Cleaning and Chunking

Chunking strongly affects retrieval quality.

### 7.1 Cleaning

-   Remove repeated headers/footers where safely detectable.
-   Normalize whitespace.
-   Preserve meaningful headings and section boundaries.
-   Preserve tables or convert them into readable text when possible.
-   Preserve units, scientific names, percentages, dosage expressions,
    and numeric values.
-   Do not remove negations or qualifiers that change scientific
    meaning.
-   Keep the original page number or section reference whenever
    available.
-   Record whether text came from normal extraction or OCR.

### 7.2 Chunking

Use structure-aware chunking where possible:

-   Prefer splitting by heading, subsection, paragraph, or meaningful
    topic.
-   Avoid splitting a symptom and its explanation into unrelated chunks.
-   Use configurable chunk size and overlap rather than hard-coded
    assumptions.
-   Keep chunks small enough for focused retrieval but large enough to
    preserve context.
-   Store chunk order and source location.
-   Do not combine unrelated crops or diseases into one chunk simply to
    reach a target size.

The final chunking parameters must be selected through retrieval
evaluation, not guesswork.

### 7.3 Chunk metadata

Each chunk should carry useful metadata, such as:

``` json
{
  "document_id": "document-identifier",
  "chunk_id": "chunk-identifier",
  "source_title": "Agricultural reference title",
  "publisher": "Publisher or organization",
  "page_number": 12,
  "section_title": "Plant nutrition",
  "language": "en",
  "crop": ["tomato"],
  "topic": ["nutrient deficiency"],
  "source_type": "research_or_extension_guide",
  "extraction_method": "pdf_text",
  "content_hash": "..."
}
```

The schema is illustrative. Inspect the current database and design
migrations that fit the existing code. Do not create duplicate fields or
incompatible schemas.

Crop and topic metadata may be unknown. Do not fabricate
classifications; allow null or an explicit unknown value.

------------------------------------------------------------------------

## 8. Embeddings and Vector Database

### 8.1 Embeddings

An embedding model converts a text passage or query into a numerical
vector representing semantic information.

AgriAI needs:

-   A document embedding function.
-   A query embedding function compatible with the document embedding
    space.
-   Batch processing for document ingestion.
-   Error handling and model configuration.
-   A consistent model/version record.

Important:

-   Document and query vectors must use compatible embedding models and
    dimensions.
-   If the embedding model changes, plan a re-embedding and re-indexing
    process.
-   Consider Arabic and English agricultural content. Test the chosen
    model with both languages and mixed-language terminology.
-   Do not assume that a model performs well in Arabic without
    evaluation.

### 8.2 Qdrant

Use Qdrant for vector storage and similarity search.

Each point should include:

-   A stable point ID.
-   The embedding vector.
-   Payload metadata, including document ID, chunk ID, source location,
    and applicable filters.

Collection dimensions and distance metric must match the selected
embedding model.

Define and document:

-   Collection name.
-   Vector dimension.
-   Distance metric.
-   Payload indexes for commonly filtered fields.
-   Document deletion and re-indexing behavior.

Do not create a new collection on every server startup.

### 8.3 PostgreSQL versus Qdrant

Use PostgreSQL for:

-   Users and accounts, if authentication is implemented.
-   Document records and processing status.
-   Source metadata.
-   Chunk text and references when appropriate.
-   Conversations and messages.
-   Feedback and evaluation records.

Use Qdrant for:

-   Embedding vectors.
-   Vector-search payloads and filters.

Keep IDs consistent between the two systems. Define what happens if a
write succeeds in one database but fails in the other.

------------------------------------------------------------------------

## 9. Retrieval System

Retrieval finds the passages that may answer a user's question. It is
not the answer-generation stage.

### 9.1 Query preparation

-   Validate the user's question.
-   Preserve the original question.
-   Optionally normalize or rewrite the query for search.
-   Detect the query language when useful.
-   Extract explicit filters such as crop, topic, or document scope only
    when supported by the question or user selection.
-   Never silently change the meaning of the question.

### 9.2 Semantic Search

Semantic search compares the query embedding with document chunk
embeddings to find passages with related meaning, even when they do not
share exact words.

Example:

-   User query: "Why are my tomato leaves becoming pale?"
-   A relevant passage may discuss chlorosis or nitrogen deficiency even
    if it does not contain the exact phrase used by the user.

### 9.3 Keyword Search

Keyword search helps find exact terms, crop names, disease names,
chemical names, and technical expressions.

### 9.4 Hybrid Search

Hybrid search combines semantic retrieval and keyword retrieval.

The implementation must:

-   Retrieve candidates from both methods.
-   Merge results using a documented fusion method.
-   Avoid duplicate chunks.
-   Preserve retrieval scores and method information for debugging.
-   Support metadata filters when relevant.

Do not claim that hybrid search is implemented until both retrieval
paths and their fusion are working.

### 9.5 Reranking

Reranking evaluates the relevance of retrieved candidates against the
original question and reorders them.

Recommended flow:

``` text
User question
  -> Semantic retrieval
  -> Keyword retrieval
  -> Candidate fusion
  -> Reranking
  -> Select final context
  -> LLM
```

Reranking should improve relevance, not introduce unsupported
information. Keep the original retrieval scores and reranker scores
available for evaluation.

### 9.6 Retrieval safeguards

-   Do not return chunks from deleted, failed, or inaccessible
    documents.
-   Apply document/user access filters if access control is introduced.
-   Limit the number of retrieved chunks and total context size.
-   Avoid sending irrelevant or duplicate context to the LLM.
-   Return an insufficient-evidence result when retrieval quality is too
    low.
-   Make retrieval parameters configurable.

------------------------------------------------------------------------

## 10. RAG Answer Generation

The RAG pipeline connects retrieval to the language model.

### 10.1 Recommended flow

``` text
Question
  -> Validate input
  -> Retrieve relevant chunks
  -> Rerank candidates
  -> Check evidence sufficiency
  -> Build grounded prompt
  -> Call LLM
  -> Validate answer and references
  -> Return answer, sources, and metadata
```

### 10.2 System behavior

The model must be instructed to:

-   Answer agricultural questions using the supplied retrieved context.
-   Distinguish facts stated by sources from general explanation.
-   Never invent a source, quotation, page number, study, or citation.
-   Say when the available sources do not adequately answer the
    question.
-   Explain uncertainty and distinguish possible causes from confirmed
    diagnoses.
-   Ask for relevant missing details when a question cannot be answered
    responsibly.
-   Use clear language appropriate for the user.
-   Preserve scientific names, measurements, and units.
-   Avoid giving unsafe pesticide or chemical instructions.
-   Recommend checking local product labels and applicable agricultural
    regulations before any pesticide use.

### 10.3 Answer structure

Where suitable, answers may contain:

1.  **Direct answer**
2.  **Possible causes or explanation**
3.  **Recommended checks or next steps**
4.  **Important cautions**
5.  **Sources**

Do not force every answer into this structure when a short direct answer
is sufficient.

### 10.4 Source references

Each returned source should include, where available:

-   Source title.
-   Publisher/organization.
-   Page number or section.
-   Document identifier.
-   Relevant excerpt or snippet.
-   Original URL/reference if stored.

The frontend must display these references clearly. A source citation
must point to a real retrieved document/chunk, not a source invented by
the LLM.

### 10.5 Agricultural safety

AgriAI is an information assistant, not a substitute for a qualified
agronomist, plant pathologist, or local agricultural authority.

For plant disease questions:

-   Symptoms may have multiple causes.
-   Do not make a definitive diagnosis from a vague text description.
-   Ask for crop, plant age, affected plant parts, symptom progression,
    location/conditions, and images when needed.
-   Clearly label hypotheses as possibilities.
-   Recommend field inspection or expert help for high-impact cases.

For fertilizers and pesticides:

-   Do not invent application rates, concentrations, intervals, or
    mixing instructions.
-   Only provide specific rates when supported by a reliable source and
    applicable context.
-   Consider crop, formulation, concentration, region, label directions,
    and local regulations.
-   Never recommend mixing products without authoritative compatibility
    guidance.
-   If evidence is missing, say so and direct the user to the product
    label or a qualified local expert.

------------------------------------------------------------------------

## 11. Proposed Backend Modules

Adapt these names to the existing repository rather than forcing a
restructure.

``` text
backend/
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   └── security.py
│   ├── api/
│   │   ├── routes/
│   │   │   ├── health.py
│   │   │   ├── documents.py
│   │   │   ├── chat.py
│   │   │   ├── conversations.py
│   │   │   └── feedback.py
│   ├── schemas/
│   │   ├── document.py
│   │   ├── chat.py
│   │   ├── source.py
│   │   └── common.py
│   ├── models/
│   │   ├── document.py
│   │   ├── conversation.py
│   │   ├── message.py
│   │   └── feedback.py
│   ├── services/
│   │   ├── document_service.py
│   │   ├── document_parser.py
│   │   ├── text_cleaner.py
│   │   ├── chunking_service.py
│   │   ├── embedding_service.py
│   │   ├── vector_store.py
│   │   ├── retrieval_service.py
│   │   ├── reranking_service.py
│   │   ├── rag_service.py
│   │   ├── llm_service.py
│   │   └── conversation_service.py
│   └── ...
├── tests/
├── migrations/
├── requirements.txt
└── .env.example
```

This is a target organization, not a requirement to rename all existing
files. Preserve the existing project structure when it is already
reasonable.

------------------------------------------------------------------------

## 12. Proposed API Design

Inspect current routes first. Reuse existing endpoints where appropriate
and avoid duplicate routes.

### Health

  Method   Endpoint              Purpose
  -------- --------------------- -----------------------------
  GET      `/api/health`         Application health
  GET      `/api/health/ready`   Check required dependencies

Health output should distinguish application availability from
dependency readiness.

### Documents

  ----------------------------------------------------------------------------------------
  Method                  Endpoint                                 Purpose
  ----------------------- ---------------------------------------- -----------------------
  POST                    `/api/documents`                         Upload a document

  GET                     `/api/documents`                         List documents

  GET                     `/api/documents/{document_id}`           Get document
                                                                   status/details

  DELETE                  `/api/documents/{document_id}`           Delete document and
                                                                   associated vectors

  POST                    `/api/documents/{document_id}/reindex`   Reprocess/re-index a
                                                                   document
  ----------------------------------------------------------------------------------------

Document upload responses should expose processing status. Do not
pretend indexing is complete if processing is still running.

### Chat and RAG

  ----------------------------------------------------------------------------------------
  Method                  Endpoint                                 Purpose
  ----------------------- ---------------------------------------- -----------------------
  POST                    `/api/chat`                              Ask a question and
                                                                   receive a grounded
                                                                   answer

  GET                     `/api/conversations`                     List conversations, if
                                                                   chat history is enabled

  GET                     `/api/conversations/{conversation_id}`   Read conversation
                                                                   messages

  DELETE                  `/api/conversations/{conversation_id}`   Delete a conversation
  ----------------------------------------------------------------------------------------

Illustrative chat request:

``` json
{
  "question": "Why are the leaves of my tomato plant turning yellow?",
  "conversation_id": null,
  "filters": {
    "crop": ["tomato"]
  }
}
```

Illustrative response:

``` json
{
  "answer": "Yellowing can have several causes...",
  "conversation_id": "conversation-id",
  "insufficient_evidence": false,
  "sources": [
    {
      "document_id": "document-id",
      "chunk_id": "chunk-id",
      "title": "Agricultural reference title",
      "page": 12,
      "section": "Nutrient deficiencies",
      "excerpt": "Relevant source passage..."
    }
  ]
}
```

These are proposed API contracts. Match the final implementation to
existing conventions and validate all request/response schemas.

### Feedback

  -----------------------------------------------------------------------
  Method                  Endpoint                Purpose
  ----------------------- ----------------------- -----------------------
  POST                    `/api/feedback`         Record
                                                  helpful/not-helpful
                                                  feedback and optional
                                                  comments

  -----------------------------------------------------------------------

Do not store unnecessary personal or sensitive information in feedback.

------------------------------------------------------------------------

# PART B --- FRONTEND

## 13. Frontend Goals

The React application should feel like a practical agricultural
assistant, not a developer documentation tool.

The primary experience is a clear chat interface where users can ask
agricultural questions and inspect the sources behind answers.

The interface should support Arabic and English if feasible. Arabic must
display correctly with right-to-left layout, while English content and
scientific names should remain readable.

Use JavaScript. Keep API calls in a dedicated API/client layer rather
than scattering raw fetch calls throughout components.

## 14. Main User Screens

### 14.1 Home / Chat

Main elements:

-   AgriAI identity and short explanation.
-   Chat message history.
-   Question input area.
-   Send button.
-   Loading/typing state.
-   Error state with retry where safe.
-   Suggested example questions.
-   Clear indication that answers are based on agricultural sources.

Example prompts:

-   ما أسباب اصفرار أوراق الطماطم؟
-   كيف أعرف أن النبات يعاني من نقص النيتروجين؟
-   ما الظروف المناسبة لزراعة محصول معين؟
-   كيف أميّز بين أعراض المرض ونقص العناصر الغذائية؟

### 14.2 Answer and Sources

Each assistant answer should support:

-   Readable answer formatting.
-   Source cards or expandable source details.
-   Source title and publisher.
-   Page/section information when available.
-   Relevant excerpt.
-   Clear indication when evidence is insufficient.
-   Helpful/not-helpful feedback.

Do not display a fake citation or a source card when the backend did not
return a valid source.

### 14.3 Document / Knowledge Management

If an admin or knowledge-manager interface is included, provide:

-   Upload agricultural reference documents.
-   Supported file types and size guidance.
-   Upload progress.
-   Processing status.
-   Indexing failure details.
-   Document title and source metadata.
-   Re-index action.
-   Delete action with confirmation.
-   Search/filter over the document list.

Only authorized users should manage the shared knowledge base.

### 14.4 Conversation History

If implemented:

-   List previous conversations.
-   Open a conversation.
-   Start a new conversation.
-   Delete a conversation with confirmation.

Do not add conversation persistence unless the backend supports it.

### 14.5 Settings / Language

Potential settings:

-   Arabic / English language selection.
-   RTL/LTR direction.
-   Basic user preferences.

Do not create settings that have no backend or frontend behavior.

------------------------------------------------------------------------

## 15. Frontend Component Structure

Adapt to the current React project. A possible structure:

``` text
frontend/
└── src/
    ├── api/
    │   ├── client.js
    │   ├── chat.js
    │   └── documents.js
    ├── components/
    │   ├── layout/
    │   ├── chat/
    │   │   ├── ChatWindow.jsx
    │   │   ├── MessageList.jsx
    │   │   ├── MessageBubble.jsx
    │   │   ├── ChatInput.jsx
    │   │   └── SourceCard.jsx
    │   ├── documents/
    │   └── common/
    ├── pages/
    │   ├── ChatPage.jsx
    │   ├── DocumentsPage.jsx
    │   └── SettingsPage.jsx
    ├── hooks/
    ├── context/
    ├── utils/
    ├── styles/
    └── App.jsx
```

Do not duplicate components or create folders just to match this
example. Follow the repository's established conventions.

## 16. Frontend Interaction Requirements

### Chat behavior

-   Show the user's message immediately.
-   Show a clear pending/loading state while the answer is generated.
-   Prevent accidental duplicate submissions.
-   Handle network errors without losing the user's question.
-   Keep long answers readable.
-   Render source references returned by the backend.
-   Support keyboard submission and accessible controls.
-   Preserve conversation context only when the backend supports it.

### Loading performance

Follow this project requirement:

-   Render the application shell and usable UI immediately.
-   Fetch API data asynchronously.
-   Use skeleton loaders for sections that are still loading.
-   Avoid full-page blocking loaders.
-   Do not block the entire interface while one independent section is
    fetching.
-   Preserve the existing design, routes, functionality, and business
    logic when improving performance.

### Responsive and accessible design

-   Support desktop and mobile widths.
-   Use readable typography and spacing.
-   Provide visible focus states.
-   Use semantic HTML and accessible labels.
-   Ensure Arabic RTL and English LTR layouts do not break mixed
    scientific terminology.
-   Show clear empty, loading, error, and success states.

------------------------------------------------------------------------

# PART C --- DATA, QUALITY, AND OPERATIONS

## 17. Agricultural Knowledge Model

The knowledge base should be organized so retrieval can use meaningful
metadata.

Potential categories:

-   Crops
-   Plant diseases
-   Pests
-   Symptoms
-   Soil
-   Irrigation
-   Fertilizers and nutrients
-   Plant growth and care
-   Agricultural climate and environment
-   Post-harvest handling

Potential metadata filters:

-   Crop name.
-   Scientific crop name.
-   Topic/category.
-   Disease or pest name.
-   Language.
-   Source organization.
-   Publication date.
-   Geographic applicability, if the source provides it.

These categories are a starting taxonomy. Do not force every document
into a single category if it covers several topics.

### Geographic relevance

Agricultural recommendations may vary by climate, soil, altitude,
season, local pest populations, and local regulations.

Where possible, the system should capture the geographic scope of a
source and ask for the user's region when it materially affects the
answer. Do not assume that a recommendation from one country applies
unchanged everywhere.

The system may eventually prioritize verified Yemen-relevant
agricultural references, but it must not invent local facts or present
an unverified local recommendation as authoritative.

## 18. RAG Evaluation

A working chatbot is not automatically a good RAG system. Evaluate
retrieval and generation separately.

### 18.1 Build an evaluation dataset

Create a set of realistic agricultural questions with:

-   Expected relevant source documents/chunks.
-   Reference answer or key facts.
-   Questions that have an answer in the knowledge base.
-   Questions that do not have enough evidence.
-   Arabic and English questions.
-   Questions using colloquial terms and scientific terminology.
-   Ambiguous questions requiring clarification.

### 18.2 Retrieval evaluation

Measure suitable metrics, such as:

-   Recall@K: whether relevant evidence appears in the top K results.
-   Precision@K: how many retrieved results are relevant.
-   MRR: how highly the first relevant result is ranked.
-   nDCG: ranking quality when graded relevance labels exist.

### 18.3 Answer evaluation

Evaluate:

-   Faithfulness to retrieved context.
-   Answer relevance.
-   Correctness against expert-reviewed reference answers.
-   Citation correctness.
-   Whether the system admits insufficient evidence.
-   Whether it asks useful clarifying questions.
-   Safety of agricultural recommendations.

Use human/expert review for important agricultural claims. Automated LLM
judging may assist but must not be the only quality check.

## 19. Testing

### Backend tests

-   Parser tests for each supported file type.
-   OCR tests for scanned documents.
-   Text cleaning and chunking tests.
-   Embedding service tests.
-   Qdrant upsert/search/delete tests.
-   PostgreSQL persistence tests.
-   Hybrid retrieval and fusion tests.
-   Reranking tests.
-   RAG prompt and answer tests.
-   Citation/source mapping tests.
-   Insufficient-evidence behavior tests.
-   API validation and error tests.

Use mocked model calls for ordinary automated tests where appropriate.
Keep a smaller integration test suite for real PostgreSQL/Qdrant/model
connections.

### Frontend tests

-   Chat input and submission.
-   Loading and error states.
-   Rendering assistant answers.
-   Rendering source cards.
-   Document upload and status display.
-   RTL/LTR behavior.
-   Responsive layout.
-   Conversation behavior if implemented.

### End-to-end acceptance test

1.  Upload a trusted agricultural reference.
2.  Verify extraction and processing status.
3.  Verify chunks and vectors are created.
4.  Ask a question answered by the reference.
5.  Verify relevant passages are retrieved.
6.  Verify the answer is grounded in those passages.
7.  Verify displayed sources point to the correct document and
    page/section.
8.  Ask a question not covered by the reference.
9.  Verify the system communicates that evidence is insufficient rather
    than inventing an answer.

------------------------------------------------------------------------

## 20. Security and Reliability

-   Validate file extensions, MIME types, and file sizes.
-   Do not trust a filename or browser-provided MIME type alone.
-   Store uploads safely; do not execute uploaded content.
-   Keep `.env` and credentials out of version control.
-   Provide `.env.example` with placeholder values only.
-   Apply CORS rules appropriate to the actual frontend origin.
-   Validate all API inputs.
-   Add rate limits where public access or expensive model calls require
    them.
-   Avoid logging API keys, private document contents, or unnecessary
    personal data.
-   Apply authentication and authorization before exposing
    admin/document-management functions publicly.
-   Handle timeouts and provider failures.
-   Do not expose internal stack traces to end users.
-   Make document deletion consistent across PostgreSQL and Qdrant.
-   Keep backups and migration procedures for persistent data.

------------------------------------------------------------------------

## 21. Configuration

Use environment variables for settings that vary between environments.

Possible settings (names are illustrative; preserve existing naming
conventions):

``` env
APP_ENV=development
APP_NAME=AgriAI
API_PREFIX=/api

DATABASE_URL=

QDRANT_URL=
QDRANT_API_KEY=
QDRANT_COLLECTION=

EMBEDDING_PROVIDER=
EMBEDDING_MODEL=

LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=

UPLOAD_DIR=
MAX_UPLOAD_SIZE_MB=

CORS_ORIGINS=
```

Rules:

-   Never commit real credentials.
-   Do not put secret keys in React environment variables.
-   Validate required settings at startup.
-   Document defaults and provider-specific settings.
-   Do not invent configuration values. Inspect existing `.env` and code
    locally, but never print secrets into chat or commit them.

------------------------------------------------------------------------

# PART D --- IMPLEMENTATION ROADMAP

## 22. Development Phases

Work in small, testable phases. Do not implement the entire roadmap in
one uncontrolled change.

### Phase 0 --- Repository audit

-   Inspect existing code and dependencies.
-   Confirm backend and frontend structure.
-   Confirm PostgreSQL and Qdrant connectivity.
-   Run existing parser tests.
-   Record current routes and features.
-   Identify reusable code and technical debt.

**Exit criteria:** A verified inventory of what works and a minimal
implementation plan.

### Phase 1 --- Agricultural knowledge ingestion

-   Define source/document metadata.
-   Improve parser output and extraction provenance.
-   Implement cleaning and structure-aware chunking.
-   Add document processing status and safe retries.
-   Persist document and chunk metadata.

**Exit criteria:** A trusted agricultural document can be uploaded,
extracted, chunked, and tracked.

### Phase 2 --- Embeddings and vector indexing

-   Select and test an embedding model.
-   Test Arabic and English retrieval suitability.
-   Generate embeddings in batches.
-   Configure Qdrant collection.
-   Index chunks with stable identifiers and metadata.
-   Support safe deletion and re-indexing.

**Exit criteria:** Indexed agricultural chunks can be retrieved from
Qdrant.

### Phase 3 --- Retrieval

-   Implement semantic search.
-   Implement keyword search.
-   Implement hybrid fusion.
-   Add metadata filters.
-   Add retrieval diagnostics and evaluation.

**Exit criteria:** Relevant agricultural evidence is consistently
returned for test questions.

### Phase 4 --- Reranking

-   Select a suitable reranker.
-   Rerank retrieved candidates.
-   Compare retrieval quality before and after reranking.
-   Tune candidate count and final context size.

**Exit criteria:** Evaluation demonstrates whether reranking improves
ranking quality.

### Phase 5 --- RAG and LLM

-   Select/configure an LLM provider.
-   Implement prompt construction.
-   Add context sufficiency checks.
-   Generate grounded answers.
-   Validate and map citations to real source chunks.
-   Add agricultural safety behavior.

**Exit criteria:** The API answers supported questions with traceable
evidence and admits when evidence is insufficient.

### Phase 6 --- React application

-   Audit and reuse the current React/Vite application.
-   Build the agricultural chat experience.
-   Display answers and sources.
-   Add loading, empty, and error states.
-   Add knowledge-management UI if required.
-   Implement Arabic RTL and English LTR.
-   Preserve fast, non-blocking rendering.

**Exit criteria:** A user can ask a question and understand the answer
and its sources through the UI.

### Phase 7 --- Evaluation and hardening

-   Build Arabic and English evaluation cases.
-   Measure retrieval quality.
-   Review answer faithfulness and citations.
-   Test unsupported questions.
-   Test agricultural safety cases.
-   Improve logging, errors, security, and performance.

**Exit criteria:** The project has repeatable quality checks and
documented known limitations.

### Phase 8 --- Deployment

-   Prepare production environment variables.
-   Configure database and Qdrant access.
-   Configure frontend/backend origins and CORS.
-   Apply migrations.
-   Configure secure file storage and backups.
-   Run production smoke tests.
-   Add monitoring for API errors, ingestion failures, and
    model-provider failures.

**Exit criteria:** A deployed system passes end-to-end acceptance tests.

------------------------------------------------------------------------

# PART E --- RULES FOR AI CODING ASSISTANTS

## 23. Mandatory Working Instructions

Any AI assistant working on this repository must follow these rules.

### 23.1 Understand before editing

-   Read this file first.
-   Inspect the actual repository before proposing file changes.
-   Do not assume the folder structure in this document exactly matches
    the current project.
-   Do not claim a feature exists unless code or a test confirms it.
-   If a required detail is unknown, inspect the code or ask one focused
    question.

### 23.2 Preserve working code

-   Continue from the existing DevDocs AI project.
-   Do not recreate the project from scratch.
-   Do not delete working parser, database, health-check, or frontend
    functionality without a demonstrated reason.
-   Prefer minimal, targeted edits.
-   Preserve existing routes, behavior, styling, and business logic
    unless the requested change requires modification.
-   Avoid unrelated refactoring.

### 23.3 Explain changes

Before a substantial change, state:

1.  What will be changed.
2.  Why it is needed.
3.  Which files are expected to change.
4.  Whether a dependency or database migration is required.

After the change, report:

-   Files changed.
-   Behavior added or fixed.
-   Commands/tests executed.
-   Test results.
-   Remaining limitations or next step.

### 23.4 Code quality

-   Use clear separation between API routes, schemas, services, and
    database access.
-   Use typed request/response validation through Pydantic on the
    backend.
-   Handle exceptions explicitly.
-   Keep configuration outside source code.
-   Avoid duplicated business logic.
-   Use stable IDs and consistent metadata.
-   Add tests for new behavior.
-   Do not add dependencies without explaining why they are needed.

### 23.5 Terminal and environment safety

-   The development environment is Omarchy Linux (Arch-based).
-   Python and Node.js are already installed.
-   VS Code is available.
-   Docker is intentionally not part of the workflow.
-   Prefer commands compatible with the existing environment.
-   Do not recommend blindly running destructive commands.
-   Before database resets, deleting files, dropping tables, or
    recreating Qdrant collections, explain the impact and request
    approval.
-   Do not replace the user's existing environment configuration with
    guessed values.

### 23.6 No fake completion

Never report that a feature is complete merely because code was
generated. Run relevant checks and distinguish:

-   Implemented.
-   Tested successfully.
-   Partially implemented.
-   Not tested.
-   Planned.

### 23.7 Scope discipline

-   Implement one phase or clearly bounded task at a time.
-   Do not jump to LLM integration before ingestion and retrieval are
    verified.
-   Do not optimize retrieval based only on intuition; use evaluation
    examples.
-   Do not add image-based disease diagnosis unless a separate
    image-analysis capability is explicitly planned, implemented, and
    evaluated.
-   Do not claim real-time weather, local agricultural alerts, or live
    market data unless a verified data provider is integrated.

------------------------------------------------------------------------

## 24. Definition of Done

A feature is complete only when:

-   Its purpose and behavior are clear.
-   It fits the existing architecture.
-   Inputs and errors are validated.
-   Relevant tests pass.
-   Existing functionality has not regressed.
-   Configuration and dependencies are documented.
-   The frontend displays meaningful loading, success, and error states
    when applicable.
-   Documentation is updated where necessary.
-   The implementation status is reported honestly.

------------------------------------------------------------------------

## 25. Immediate Next Steps

The next development session should not begin by writing the entire RAG
system.

Start with this exact sequence:

1.  Inspect the existing DevDocs AI repository.
2.  Confirm the current backend and frontend folders and entry points.
3.  Verify FastAPI, PostgreSQL, and Qdrant health.
4.  Run the existing document parser test.
5.  Inspect current document models, routes, and services.
6.  Identify which ingestion steps already exist and which are missing.
7.  Design the agricultural document metadata and chunking improvements.
8.  Implement only the first missing ingestion step.
9.  Test it before proceeding.

**First milestone:** Successfully ingest one trusted agricultural PDF,
extract its text, create meaningful chunks, store the document metadata,
and make the chunks ready for embedding/indexing.

------------------------------------------------------------------------

## 26. Project Principles

The project should consistently prioritize:

1.  **Evidence over confident-sounding guesses.**
2.  **Traceable sources over unsupported answers.**
3.  **Agricultural relevance over generic chatbot behavior.**
4.  **Arabic and English usability.**
5.  **Small verified changes over large rewrites.**
6.  **Reuse of existing working code.**
7.  **Measurable retrieval and answer quality.**
8.  **Agricultural safety and clear uncertainty.**

**Final instruction:** Treat this document as the project blueprint.
Treat the actual repository and passing tests as the authority on
implementation status. When this document and the code disagree, report
the discrepancy and verify before changing the code.
