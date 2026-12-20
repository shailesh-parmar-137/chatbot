# Decisions and evidence

The customer frontend lists products with limit and page and retrieves details by slug. A read-only Synnnc sample returned a paginated data.data envelope with 16 total records at inspection time. The list omits descriptive fields. Import details separately and ignore pagination URLs and asset links. Use min_price as a starting price, never invent a variant price.

The available local Llama 3.2 model can select a supported excerpt. Exact numeric answers are rendered from trusted fields. Use EmbeddingGemma for both sides of semantic search. A change to the embedding model requires reindexing. One vector per product is sufficient for this short catalog. Training is unnecessary.

A script plus an isolated frame permits local integration tests without changing the website. A remote website cannot use a developer laptop's loopback URL as a shared service. Production hosting requires separate design and approval.
