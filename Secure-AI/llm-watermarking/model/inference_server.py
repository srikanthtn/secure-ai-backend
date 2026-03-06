from flask import Flask, request, jsonify
from transformers import AutoModelForCausalLM, AutoTokenizer, LogitsProcessor, LogitsProcessorList
import torch
import hashlib

app = Flask(__name__)

model_name = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")

class KGWLogitsProcessor(LogitsProcessor):
    def __init__(self, secret_key: bytes, green_ratio: float = 0.5, bias: float = 3.0):
        self.secret_key = secret_key
        self.green_ratio = green_ratio
        self.bias = bias

    def _get_green_list(self, prev_token_id: int, vocab_size: int):
        # Deterministic green list based on previous token and secret key
        seed_str = f"{self.secret_key.hex()}-{prev_token_id}"
        seed = int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2**32)
        torch.manual_seed(seed)
        
        perm = torch.randperm(vocab_size)
        green_size = int(vocab_size * self.green_ratio)
        return perm[:green_size]

    def __call__(self, input_ids: torch.LongTensor, scores: torch.FloatTensor) -> torch.FloatTensor:
        vocab_size = scores.shape[-1]
        for i in range(input_ids.shape[0]):
            prev_token = input_ids[i, -1].item()
            green_list = self._get_green_list(prev_token, vocab_size)
            # Apply bias to green list tokens
            scores[i, green_list] += self.bias
        return scores

@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    prompt = data.get('prompt', 'Artificial intelligence is')
    max_length = data.get('length', 50)
    secret = data.get('secret', 'ai-security-expert-key').encode()
    green_ratio = data.get('green_ratio', 0.5)
    bias = data.get('bias', 3.0)

    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    
    logits_processors = LogitsProcessorList([
        KGWLogitsProcessor(secret, green_ratio, bias)
    ])

    outputs = model.generate(
        **inputs, 
        max_new_tokens=max_length,
        logits_processor=logits_processors,
        do_sample=True,
        top_p=0.9
    )

    generated_text = tokenizer.decode(outputs[0], skip_special_tokens=True)
    
    # Simple token return for the Go backend to process stats if needed
    tokens = outputs[0].tolist()

    return jsonify({
        "text": generated_text,
        "tokens": tokens
    })

if __name__ == '__main__':
    app.run(port=5000)
