import os
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer
from typing import List, Optional, Dict
import time

from watermark import apply_watermark_bias, get_green_list
from detection import detect_watermark

app = FastAPI(title="Production LLM Watermarking Service")

# --- Configuration ---
MODEL_ID = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
SECRET_KEY = os.getenv("WATERMARK_SECRET_KEY", "ai-security-expert-key")
GAMMA = 0.5
DELTA = 2.0

# --- State ---
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Loading model on {device}...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID).to(device)
model.eval()

class GenerateRequest(BaseModel):
    prompt: str
    max_tokens: Optional[int] = 50
    temperature: Optional[float] = 0.7
    secret: Optional[str] = None
    green_ratio: Optional[float] = 0.5

class GenerateResponse(BaseModel):
    generated_text: str
    watermark_score: float
    is_watermarked: bool
    confidence: float
    total_tokens: int
    tokens: List[int]

class DetectRequest(BaseModel):
    text: str
    secret: Optional[str] = None
    green_ratio: Optional[float] = 0.5

class DetectResponse(BaseModel):
    z_score: float
    decision: str
    confidence: float
    token_flags: List[bool]
    token_words: List[str]

@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    try:
        inputs = tokenizer(request.prompt, return_tensors="pt").to(device)
        input_ids = inputs["input_ids"]
        
        # Resolve secret and parameters
        current_secret = request.secret or str(SECRET_KEY)
        current_gamma = request.green_ratio or GAMMA
        
        generated_tokens = []
        
        # Manual Autoregressive Generation Loop
        for _ in range(request.max_tokens):
            with torch.no_grad():
                outputs = model(input_ids)
                next_token_logits = outputs.logits[:, -1, :]
                
                # Apply Watermark
                prev_token_id = input_ids[0, -1].item()
                green_list = get_green_list(prev_token_id, tokenizer.vocab_size, current_secret, current_gamma)
                watermarked_logits = apply_watermark_bias(next_token_logits, green_list, DELTA)
                
                # Temperature Scaling and Sampling
                scaled_logits = watermarked_logits / (request.temperature if request.temperature > 0 else 1.0)
                probs = torch.softmax(scaled_logits, dim=-1)
                next_token = torch.multinomial(probs, num_samples=1)
                
                generated_tokens.append(next_token.item())
                input_ids = torch.cat([input_ids, next_token], dim=-1)
                
                # End if EOS token reached
                if next_token.item() == tokenizer.eos_token_id:
                    break
        
        # Audit the generated portion
        results = detect_watermark(generated_tokens, tokenizer.vocab_size, current_secret, tokenizer, current_gamma)
        
        generated_text = tokenizer.decode(generated_tokens, skip_special_tokens=True)
        
        return GenerateResponse(
            generated_text=generated_text,
            watermark_score=results["z_score"],
            is_watermarked=results["is_watermarked"],
            confidence=results["confidence"],
            total_tokens=len(generated_tokens),
            tokens=generated_tokens
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/detect", response_model=DetectResponse)
async def detect(request: DetectRequest):
    try:
        # Resolve secret key
        current_secret = request.secret or SECRET_KEY
        
        # Tokenize the input text using the llama tokenizer
        tokens = tokenizer.encode(request.text, add_special_tokens=False)
        
        # Run detection
        results = detect_watermark(tokens, tokenizer.vocab_size, current_secret, tokenizer, request.green_ratio or GAMMA)
        
        return DetectResponse(
            z_score=results["z_score"],
            decision="WATERMARKED" if results["is_watermarked"] else "CLEAN",
            confidence=results["confidence"],
            token_flags=results["token_flags"],
            token_words=results["token_words"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "online", "device": device, "model": MODEL_ID}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
