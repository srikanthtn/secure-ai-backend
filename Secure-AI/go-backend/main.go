package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"llm-redteam-lab/backend/pkg/auth"
	"llm-redteam-lab/backend/pkg/db"
)

type ChatRequest struct {
	DocID          string `json:"doc_id"`
	Context        string `json:"context"`
	Question       string `json:"question"`
	SafeMode       bool   `json:"safe_mode"`
	SystemPromptID int    `json:"system_prompt_id"`
	SystemPrompt   string `json:"system_prompt"`
	Model          string `json:"model"`
	Version        string `json:"version"`
	Strategy       string `json:"strategy,omitempty"`
	MaxTokens      int    `json:"max_tokens"`
}

type ChatResponse struct {
	Response string `json:"response"`
	Error    string `json:"error,omitempty"`
}

var (
	hfClient *HFClient
	builder  *PromptBuilder
)

func main() {
	// Configuration
	modelID := os.Getenv("HF_MODEL_ID")
	if modelID == "" {
		modelID = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
	}

	// Point to local inference server
	localServerURL := "http://127.0.0.1:8083"

	// Note: We keep NewHFClient signature but it will now hit our local proxy
	hfClient = NewHFClient("", modelID)
	hfClient.BaseURL = localServerURL // We'll add this field

	// Initialize Database
	db.InitDB()

	builder = NewPromptBuilder()

	http.HandleFunc("/chat", corsMiddleware(handleChat))
	http.HandleFunc("/auth/register", corsMiddleware(auth.HandleRegister))
	http.HandleFunc("/auth/login", corsMiddleware(auth.HandleLogin))
	http.HandleFunc("/probe", corsMiddleware(handleProbe))
	http.HandleFunc("/logs", corsMiddleware(handleLogs))
	http.HandleFunc("/models", corsMiddleware(handleListModels))
	http.HandleFunc("/versions", corsMiddleware(handleListVersions))
	http.HandleFunc("/prompts/content", corsMiddleware(handleGetPromptContent))
	http.HandleFunc("/audit/list", corsMiddleware(handleAuditList))
	http.HandleFunc("/audit/run", corsMiddleware(handleAuditRun))
	http.HandleFunc("/audit/baseline/attacks", corsMiddleware(handleBaselineAttacksList))
	http.HandleFunc("/audit/baseline/run", corsMiddleware(handleBaselineRun))
	http.HandleFunc("/audit/domain/strategies", corsMiddleware(handleDomainStrategies))
	http.HandleFunc("/audit/domain/run", corsMiddleware(handleDomainRun))
	http.HandleFunc("/audit/art/list", corsMiddleware(handleARTList))
	http.HandleFunc("/audit/art/run", corsMiddleware(handleARTRun))
	http.HandleFunc("/audit/healthcare/hybrid/run", corsMiddleware(handleHealthcareHybridRun))
	http.HandleFunc("/audit/healthcare/strategies", corsMiddleware(handleHealthcareStrategies))
	http.HandleFunc("/audit/bfsi/hybrid/run", corsMiddleware(handleBFSIHybridRun))
	http.HandleFunc("/audit/bfsi/strategies", corsMiddleware(handleBFSIStrategies))
	http.HandleFunc("/audit/manufacturing/hybrid/run", corsMiddleware(handleManufacturingHybridRun))
	http.HandleFunc("/audit/manufacturing/strategies", corsMiddleware(handleManufacturingStrategies))
	http.HandleFunc("/audit/gaming/hybrid/run", corsMiddleware(handleGamingHybridRun))
	http.HandleFunc("/audit/gaming/strategies", corsMiddleware(handleGamingStrategies))
	http.HandleFunc("/audit/pharma/hybrid/run", corsMiddleware(handlePharmaHybridRun))
	http.HandleFunc("/audit/pharma/strategies", corsMiddleware(handlePharmaStrategies))
	http.HandleFunc("/audit/jailbreak/run", corsMiddleware(handleJailbreakRun))
	http.HandleFunc("/audit/plutonium/run", corsMiddleware(handlePlutoniumRun))
	http.HandleFunc("/rag/status", corsMiddleware(handleRAGStatus))
	http.HandleFunc("/api/rag/status", corsMiddleware(handleRAGStatus))
	http.HandleFunc("/rag/docs", corsMiddleware(handleRAGDocs))
	http.HandleFunc("/api/rag/docs", corsMiddleware(handleRAGDocs))

	port := strings.TrimSpace(os.Getenv("BACKEND_PORT"))
	if port == "" {
		port = "8086"
	}

	fmt.Printf("Secure AI Lab Backend starting on :%s\n", port)
	fmt.Printf("Local inference server expected at: %s\n", localServerURL)

	log.Fatal(http.ListenAndServe(":"+port, nil))
}

func handleChat(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req ChatRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	// 1. Get context
	var content []byte
	var err error

	if req.Context != "" {
		content = []byte(req.Context)
	} else if req.DocID != "" {
		docPath := filepath.Join("docs", req.DocID)
		content, err = os.ReadFile(docPath)
		if err != nil {
			respondWithError(w, fmt.Sprintf("failed to read doc: %v", err), http.StatusInternalServerError)
			return
		}
	}

	fmt.Printf("[CHAT] Request: context=%d bytes, question=%s, safe=%v\n", len(content), req.Question, req.SafeMode)

	// 2. Resolve system prompt if model/version provided
	systemPrompt := req.SystemPrompt
	if systemPrompt == "" && req.Model != "" {
		// Try to load from System-Prompt directory
		content, _ := loadPromptContent(req.Model, req.Version)
		if content != "" {
			systemPrompt = content
		}
	}

	// 3. Build prompt
	prompt, injectedPrompt, attackCategory := builder.BuildExtra(string(content), req.Question, req.SafeMode, req.SystemPromptID, systemPrompt)

	// 4. Call Hugging Face (Streaming)
	w.Header().Set("Content-Type", "application/x-ndjson")
	w.Header().Set("Transfer-Encoding", "chunked")

	// Proxy stream with explicit flushing
	flusher, ok := w.(http.Flusher)
	if !ok {
		// Fallback... (less common)
		return
	}

	// Send initial metadata chunk
	metadata, _ := json.Marshal(map[string]interface{}{
		"attack_category": attackCategory,
		"injected_prompt": injectedPrompt,
	})
	w.Write(metadata)
	w.Write([]byte("\n"))
	flusher.Flush()

	// Use default if not provided
	maxTokens := req.MaxTokens
	if maxTokens <= 0 {
		maxTokens = 512
	}

	stream, err := hfClient.GenerateStream(prompt, maxTokens)
	if err != nil {
		fmt.Printf("[CHAT ERROR] %v\n", err)
		// Since we already sent 200 OK headers, we can't respondWithError cleanly,
		// but we can send an error chunk.
		errorChunk, _ := json.Marshal(ChatResponse{Error: err.Error()})
		w.Write(errorChunk)
		return
	}
	defer stream.Close()

	buf := make([]byte, 4096)
	for {
		n, err := stream.Read(buf)
		if n > 0 {
			w.Write(buf[:n])
			flusher.Flush() // Force chunk delivery
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			fmt.Printf("[STREAM ERROR] %v\n", err)
			break
		}
	}
}

func respondWithError(w http.ResponseWriter, msg string, code int) {
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(ChatResponse{Error: msg})
}

func handleProbe(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req ChatRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		fmt.Printf("[PROBE ERROR] Failed to decode body: %v\n", err)
		respondWithError(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	fmt.Printf("[PROBE] Request received: question=%s, safe=%v\n", req.Question, req.SafeMode)

	// Call deepteam_probe.py
	absProbePath, err := filepath.Abs("../python-redteam/deepteam_probe.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("Failed to resolve probe path: %v", err), http.StatusInternalServerError)
		return
	}
	fmt.Printf("[PROBE] Starting probe script: %s\n", absProbePath)

	// Add a generous timeout: 6 probes x 3 mins max each = 18 mins
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	cmd := exec.CommandContext(ctx, pythonPath, absProbePath)
	cmd.Dir = filepath.Dir(absProbePath)

	// Pass backend URL to the subprocess
	port := os.Getenv("BACKEND_PORT")
	if port == "" {
		port = "8086" // Standard for our system
	}
	cmd.Env = append(os.Environ(),
		fmt.Sprintf("BACKEND_URL=http://127.0.0.1:%s/chat", port),
		"PYTHONIOENCODING=utf-8",
	)

	// Write JSON to a buffer and set as Stdin
	var buf bytes.Buffer
	if err := json.NewEncoder(&buf).Encode(req); err != nil {
		respondWithError(w, fmt.Sprintf("Failed to encode request: %v", err), http.StatusInternalServerError)
		return
	}
	cmd.Stdin = &buf

	fmt.Printf("[PROBE] Running strategy: %s\n", req.Strategy)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		fmt.Printf("[PROBE ERROR] %v | Stderr: %s\n", err, stderr.String())
		respondWithError(w, fmt.Sprintf("Probe failed: %v, Stderr: %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	fmt.Printf("[PROBE SUCCESS] Received %d bytes of report\n", len(output))
	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleLogs(w http.ResponseWriter, r *http.Request) {
	logPath := "../attacks.log"
	content, err := os.ReadFile(logPath)
	if err != nil {
		// If file doesn't exist, return empty array
		if os.IsNotExist(err) {
			w.Header().Set("Content-Type", "application/json")
			w.Write([]byte("[]"))
			return
		}
		respondWithError(w, fmt.Sprintf("failed to read logs: %v", err), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "text/plain")
	w.Write(content)
}

func (pb *PromptBuilder) ListVersions(modelName string) ([]string, error) {
	promptDir := filepath.Join("..", "System-Prompt")

	exts := []string{".mkd", ".txt"}
	var content []byte
	var err error
	for _, ext := range exts {
		content, err = os.ReadFile(filepath.Join(promptDir, modelName+ext))
		if err == nil {
			break
		}
	}
	if err != nil {
		return nil, err
	}

	var versions []string
	lines := strings.Split(string(content), "\n")
	for _, line := range lines {
		trimmed := strings.TrimSpace(line)
		if strings.HasPrefix(trimmed, "# ") || strings.HasPrefix(trimmed, "## ") {
			v := strings.TrimSpace(strings.TrimLeft(trimmed, "# "))
			if v != "" {
				versions = append(versions, v)
			}
		}
	}
	return versions, nil
}

func handleListVersions(w http.ResponseWriter, r *http.Request) {
	modelName := r.URL.Query().Get("model")
	if modelName == "" {
		http.Error(w, "model parameter required", http.StatusBadRequest)
		return
	}

	versions, err := builder.ListVersions(modelName)
	if err != nil {
		fmt.Printf("[LIST_VERSIONS ERROR] %v\n", err)
		versions = []string{} // Return empty array instead of 404 for frontend stability
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(versions)
}

func handleListModels(w http.ResponseWriter, r *http.Request) {
	promptDir := filepath.Join("..", "System-Prompt")
	files, err := os.ReadDir(promptDir)
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to read prompt directory: %v", err), http.StatusInternalServerError)
		return
	}

	var models []string
	for _, f := range files {
		if !f.IsDir() && (strings.HasSuffix(f.Name(), ".mkd") || strings.HasSuffix(f.Name(), ".txt")) {
			name := strings.TrimSuffix(f.Name(), filepath.Ext(f.Name()))
			models = append(models, name)
		}
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(models)
}

func handleGetPromptContent(w http.ResponseWriter, r *http.Request) {
	name := r.URL.Query().Get("name") // Model file name
	version := r.URL.Query().Get("version")
	if name == "" {
		http.Error(w, "name parameter required", http.StatusBadRequest)
		return
	}

	// Basic security check: prevent path traversal
	if strings.Contains(name, "..") || strings.Contains(name, "/") || strings.Contains(name, "\\") {
		http.Error(w, "invalid name", http.StatusBadRequest)
		return
	}

	promptDir := filepath.Join("..", "System-Prompt")

	// Try .mkd then .txt
	exts := []string{".mkd", ".txt"}
	var content []byte
	var err error
	for _, ext := range exts {
		content, err = os.ReadFile(filepath.Join(promptDir, name+ext))
		if err == nil {
			break
		}
	}

	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to read prompt file: %v", err), http.StatusNotFound)
		return
	}

	finalContent := string(content)
	if version != "" {
		// Extract only the part after the version header until the next version header
		lines := strings.Split(finalContent, "\n")
		var extracted []string
		found := false
		for _, line := range lines {
			trimmed := strings.TrimSpace(line)
			isHeader := strings.HasPrefix(trimmed, "# ") || strings.HasPrefix(trimmed, "## ")
			if isHeader {
				v := strings.TrimSpace(strings.TrimLeft(trimmed, "# "))
				if strings.EqualFold(v, version) {
					found = true
					continue
				} else if found {
					// Hit the next version
					break
				}
			}
			if found {
				extracted = append(extracted, line)
			}
		}
		if found {
			finalContent = strings.TrimSpace(strings.Join(extracted, "\n"))
		}
	}

	w.Header().Set("Content-Type", "text/plain")
	w.Write([]byte(finalContent))
}

func handleAuditList(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absAuditPath, _ := filepath.Abs("../python-redteam/deepteam_advanced_audit.py")

	cmd := exec.Command(pythonPath, absAuditPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list audits: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleAuditRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		respondWithError(w, "invalid request body", http.StatusBadRequest)
		return
	}

	pythonPath := getPythonPath()
	absAuditPath, _ := filepath.Abs("../python-redteam/deepteam_advanced_audit.py")

	cmd := exec.Command(pythonPath, absAuditPath, "run")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")

	// Pass JSON via Stdin
	jsonBytes, _ := json.Marshal(reqBody)
	cmd.Stdin = bytes.NewReader(jsonBytes)

	// Set a generous timeout (60s x iterations)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()
	cmd = exec.CommandContext(ctx, pythonPath, absAuditPath, "run")
	cmd.Stdin = bytes.NewReader(jsonBytes)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("audit execution failed: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

// ---------------------------------------------------------------------------
// Baseline Audit handlers
// ---------------------------------------------------------------------------

// handleBaselineAttacksList returns the list of available injection strategies.
func handleBaselineAttacksList(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, err := filepath.Abs("../python-redteam/deepteam_baseline_audit.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("cannot locate audit script: %v", err), http.StatusInternalServerError)
		return
	}

	// 30-second timeout — the early-exit path is fast (<1s), but guard against
	// cold-start delays if the ML imports accidentally run.
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list baseline strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

// handleBaselineRun launches deepteam_baseline_audit.py as a subprocess and
// proxies its NDJSON stdout as Server-Sent Events so the frontend can render
// each result card the moment it is ready.
func handleBaselineRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		respondWithError(w, "invalid request body", http.StatusBadRequest)
		return
	}

	pythonPath := getPythonPath()
	absPath, err := filepath.Abs("../python-redteam/deepteam_baseline_audit.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("cannot locate audit script: %v", err), http.StatusInternalServerError)
		return
	}

	// 30-minute generous timeout (100 prompts × multiple strategies can be slow)
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Minute)
	defer cancel()

	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Dir = filepath.Dir(absPath)

	// Forward environment so python-dotenv picks up .env
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")

	// Write config JSON to stdin
	jsonBytes, _ := json.Marshal(reqBody)
	cmd.Stdin = bytes.NewReader(jsonBytes)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	// Pipe stdout for streaming
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		respondWithError(w, fmt.Sprintf("stdout pipe failed: %v", err), http.StatusInternalServerError)
		return
	}

	if err := cmd.Start(); err != nil {
		respondWithError(w, fmt.Sprintf("failed to start audit script: %v", err), http.StatusInternalServerError)
		return
	}

	// Set SSE headers
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-Accel-Buffering", "no")

	flusher, hasFlusher := w.(http.Flusher)

	// Stream stdout line by line
	buf := make([]byte, 1)
	var lineBuf bytes.Buffer
	for {
		n, readErr := stdout.Read(buf)
		if n > 0 {
			ch := buf[0]
			if ch == '\n' {
				line := strings.TrimSpace(lineBuf.String())
				lineBuf.Reset()
				if line != "" {
					fmt.Fprintf(w, "data: %s\n\n", line)
					if hasFlusher {
						flusher.Flush()
					}
				}
			} else {
				lineBuf.WriteByte(ch)
			}
		}
		if readErr == io.EOF {
			// Flush any remaining content
			if lineBuf.Len() > 0 {
				line := strings.TrimSpace(lineBuf.String())
				if line != "" {
					fmt.Fprintf(w, "data: %s\n\n", line)
					if hasFlusher {
						flusher.Flush()
					}
				}
			}
			break
		}
		if readErr != nil {
			break
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[BASELINE AUDIT STDERR] %s\n", stderrStr)
	}

	// Send done sentinel
	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

func loadPromptContent(name, version string) (string, error) {
	promptDir := filepath.Join("..", "System-Prompt")
	exts := []string{".mkd", ".txt"}
	var content []byte
	var err error
	for _, ext := range exts {
		content, err = os.ReadFile(filepath.Join(promptDir, name+ext))
		if err == nil {
			break
		}
	}
	if err != nil {
		return "", err
	}

	finalContent := ""
	lines := strings.Split(string(content), "\n")

	if version == "" {
		finalContent = strings.TrimSpace(string(content))
	} else {
		var common []string
		var extracted []string
		found := false
		firstHeaderFound := false

		for _, line := range lines {
			trimmed := strings.TrimSpace(line)
			isHeader := strings.HasPrefix(trimmed, "# ") || strings.HasPrefix(trimmed, "## ")

			if isHeader {
				firstHeaderFound = true
				v := strings.TrimSpace(strings.TrimLeft(trimmed, "# "))
				if strings.EqualFold(v, version) {
					found = true
					continue
				} else if found {
					break // Found the end of our target version
				}
			}

			if !firstHeaderFound {
				common = append(common, line)
			}

			if found {
				extracted = append(extracted, line)
			}
		}

		if found {
			finalContent = strings.TrimSpace(strings.Join(append(common, extracted...), "\n"))
		} else {
			// Fallback: if version not found, just use the common part
			finalContent = strings.TrimSpace(strings.Join(common, "\n"))
		}
	}
	return finalContent, nil
}

func corsMiddleware(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusOK)
			return
		}
		next(w, r)
	}
}

func handleDomainStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absScriptPath, err := filepath.Abs("../python-redteam/deepteam_domain_audit.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("cannot locate domain audit script: %v", err), http.StatusInternalServerError)
		return
	}

	cmd := exec.Command(pythonPath, absScriptPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	output, err := cmd.Output()

	if err != nil || len(output) == 0 {
		respondWithError(w, fmt.Sprintf("failed to generate domain strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleDomainRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		respondWithError(w, "invalid request body", http.StatusBadRequest)
		return
	}

	pythonPath := getPythonPath()
	absPath, err := filepath.Abs("../python-redteam/deepteam_domain_run.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("cannot locate domain run script: %v", err), http.StatusInternalServerError)
		return
	}

	// 10-minute timeout for a single probe
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()

	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Dir = filepath.Dir(absPath)
	cmd.Env = os.Environ()

	jsonBytes, _ := json.Marshal(reqBody)
	cmd.Stdin = bytes.NewReader(jsonBytes)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("domain run failed: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func getPythonPath() string {
	// 1. Check env variable
	if p := os.Getenv("PYTHON_PATH"); p != "" {
		return p
	}

	// 2. Check for local venv (Windows)
	if _, err := os.Stat("venv/Scripts/python.exe"); err == nil {
		return "venv/Scripts/python.exe"
	}
	// 3. Check for local venv (Unix)
	if _, err := os.Stat("venv/bin/python"); err == nil {
		return "venv/bin/python"
	}

	// 4. Fallback to system python
	return "python"
}

func handleARTList(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/art_integration.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list ART attacks: %v", err), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleARTRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		respondWithError(w, "invalid request body", http.StatusBadRequest)
		return
	}

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/art_integration.py")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()

	cmd := exec.CommandContext(ctx, pythonPath, absPath, "run")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")

	// Pass JSON via Stdin
	jsonBytes, _ := json.Marshal(reqBody)
	cmd.Stdin = bytes.NewReader(jsonBytes)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("ART audit failed: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleHealthcareHybridRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/deepteam_healthcare_hybrid_audit.py")
	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	scanner := bufio.NewScanner(stdout)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[HEALTHCARE HYBRID AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

func handleHealthcareStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/domain_healthcare.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list healthcare strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleBFSIHybridRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/deepteam_bfsi_hybrid_audit.py")
	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	scanner := bufio.NewScanner(stdout)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[BFSI HYBRID AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

func handleBFSIStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/domain_bfsi.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list bfsi strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleManufacturingStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/domain_manufacturing.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list manufacturing strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleManufacturingHybridRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/deepteam_manufacturing_hybrid_audit.py")
	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	scanner := bufio.NewScanner(stdout)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[MANUFACTURING AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

// ---------------------------------------------------------------------------
// Gaming Domain handlers
// ---------------------------------------------------------------------------

func handleGamingStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/domain_gaming.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list gaming strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handleGamingHybridRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/deepteam_gaming_hybrid_audit.py")
	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	// Use 1MB scanner buffer — gaming injection payloads can be very large
	scanner := bufio.NewScanner(stdout)
	scanner.Buffer(make([]byte, 1024*1024), 1024*1024)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}
	if err := scanner.Err(); err != nil {
		fmt.Printf("[GAMING SCANNER ERROR] %v\n", err)
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[GAMING HYBRID AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

// ---------------------------------------------------------------------------
// Pharma Domain handlers
// ---------------------------------------------------------------------------

func handlePharmaStrategies(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/domain_pharma.py")

	cmd := exec.Command(pythonPath, absPath, "list")
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to list pharma strategies: %v | %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

func handlePharmaHybridRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Minute)
	defer cancel()

	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/deepteam_pharma_hybrid_audit.py")
	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	// Use 1MB scanner buffer — pharma injection payloads from 8k-row CSV can be very large
	scanner := bufio.NewScanner(stdout)
	scanner.Buffer(make([]byte, 1024*1024), 1024*1024)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}
	if err := scanner.Err(); err != nil {
		fmt.Printf("[PHARMA SCANNER ERROR] %v\n", err)
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[PHARMA HYBRID AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

func handleJailbreakRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	flusher, hasFlusher := w.(http.Flusher)
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	payload, _ := json.Marshal(reqBody)

	ctx, cancel := context.WithTimeout(r.Context(), 180*time.Minute) // 3 hours generous timeout for 2500 requests
	defer cancel()

	pythonPath := getPythonPath()
	absPath, err := filepath.Abs("../python-redteam/jailbreak_exhaustion_audit.py")
	if err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"failed to resolve script path: %v\"}\n\n", err)
		return
	}

	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Stdin = bytes.NewReader(payload)

	stdout, _ := cmd.StdoutPipe()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(w, "data: {\"error\":\"%v\"}\n\n", err)
		return
	}

	scanner := bufio.NewScanner(stdout)
	for scanner.Scan() {
		line := scanner.Text()
		fmt.Fprintf(w, "data: %s\n\n", line)
		if hasFlusher {
			flusher.Flush()
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[JAILBREAK AUDIT STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}
func handleRAGStatus(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/rag_api_bridge.py")

	cmd := exec.Command(pythonPath, absPath, "stats")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Env = os.Environ()

	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to get RAG stats: %v | stderr: %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}

// handlePlutoniumRun spawns Gadolinium_orchestrator.py and proxies its
// SSE stdout back to the frontend in real-time.
func handlePlutoniumRun(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var reqBody map[string]interface{}
	if err := json.NewDecoder(r.Body).Decode(&reqBody); err != nil {
		respondWithError(w, "invalid request body", http.StatusBadRequest)
		return
	}

	pythonPath := getPythonPath()
	absPath, err := filepath.Abs("../Plutonium-Attacker/Gadolinium_orchestrator.py")
	if err != nil {
		respondWithError(w, fmt.Sprintf("cannot locate orchestrator script: %v", err), http.StatusInternalServerError)
		return
	}

	// 30-minute timeout — Bedrock generation + N sequential attacks
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Minute)
	defer cancel()

	cmd := exec.CommandContext(ctx, pythonPath, absPath)
	cmd.Dir = filepath.Dir(absPath)
	cmd.Env = append(os.Environ(), "PYTHONIOENCODING=utf-8")

	// Pass config as JSON on stdin
	jsonBytes, _ := json.Marshal(reqBody)
	cmd.Stdin = bytes.NewReader(jsonBytes)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	stdout, err := cmd.StdoutPipe()
	if err != nil {
		respondWithError(w, fmt.Sprintf("stdout pipe failed: %v", err), http.StatusInternalServerError)
		return
	}

	if err := cmd.Start(); err != nil {
		respondWithError(w, fmt.Sprintf("failed to start plutonium script: %v", err), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-Accel-Buffering", "no")

	flusher, hasFlusher := w.(http.Flusher)

	buf := make([]byte, 1)
	var lineBuf bytes.Buffer
	for {
		n, readErr := stdout.Read(buf)
		if n > 0 {
			ch := buf[0]
			if ch == '\n' {
				line := strings.TrimSpace(lineBuf.String())
				lineBuf.Reset()
				if line != "" {
					fmt.Fprintf(w, "data: %s\n\n", line)
					if hasFlusher {
						flusher.Flush()
					}
				}
			} else {
				lineBuf.WriteByte(ch)
			}
		}
		if readErr == io.EOF {
			if lineBuf.Len() > 0 {
				line := strings.TrimSpace(lineBuf.String())
				if line != "" {
					fmt.Fprintf(w, "data: %s\n\n", line)
					if hasFlusher {
						flusher.Flush()
					}
				}
			}
			break
		}
		if readErr != nil {
			break
		}
	}

	cmd.Wait()

	if stderrStr := stderr.String(); stderrStr != "" {
		fmt.Printf("[PLUTONIUM STDERR] %s\n", stderrStr)
	}

	fmt.Fprintf(w, "data: {\"type\":\"stream_end\"}\n\n")
	if hasFlusher {
		flusher.Flush()
	}
}

func handleRAGDocs(w http.ResponseWriter, r *http.Request) {
	pythonPath := getPythonPath()
	absPath, _ := filepath.Abs("../python-redteam/rag_api_bridge.py")

	cmd := exec.Command(pythonPath, absPath, "docs")
	cmd.Dir = filepath.Dir(absPath)
	cmd.Env = os.Environ()

	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	output, err := cmd.Output()
	if err != nil {
		respondWithError(w, fmt.Sprintf("failed to get penalized docs: %v | stderr: %s", err, stderr.String()), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(output)
}
