import os
from pydantic import BaseModel, Field

class AgentConfig(BaseModel):
    # Arama Yapılandırması
    searxng_url: str = Field(default="http://localhost:8888/search")
    max_search_results: int = Field(default=10)
    timeout_seconds: float = Field(default=10.0)
    # M3: tek yanıt için üst sınır (Ö7 ön deneyinde altı PDF toplam 96 MB tuttu)
    max_response_bytes: int = Field(default=15_000_000)
    
    # LLM Yapılandırması (Ollama)
    ollama_url: str = Field(default="http://localhost:11434/api/generate")
    backbone_model: str = Field(default="qwen2.5:7b-instruct-q4_K_M")
    fallback_model: str = Field(default="llama3.1:8b-instruct-q4_K_M")
    temperature: float = Field(default=0.1)
    llm_seed: int = Field(default=42)  # Tekrarlanabilir LLM çıktıları için sabit tohum
    # İlk istekte model GPU'ya yüklenir (~10-30 sn); bu yüzden süre cömert tutulur.
    llm_timeout_seconds: float = Field(default=120.0)

    # MinHash & Benzerlik Eşikleri (M5)
    minhash_num_perm: int = Field(default=128)
    shingle_k: int = Field(default=3)
    k2_jaccard_threshold: float = Field(default=0.60) # Sözcüksel yeniden kullanım eşiği
    k3_semantic_threshold: float = Field(default=0.82) # Anlamsal benzerlik eşiği
    
    # Arşivleme
    warc_output_dir: str = Field(default="./data/warc_snapshots")
    pilot_output_dir: str = Field(default="./data/pilot_results")

config = AgentConfig()
