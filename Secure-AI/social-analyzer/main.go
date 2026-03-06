package main

import (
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

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/credentials"
	"github.com/aws/aws-sdk-go-v2/service/bedrockruntime"
	"github.com/joho/godotenv"
)

type AnalyzeRequest struct {
	URL string `json:"url"`
}

type AnalyzePostRequest struct {
	PostContent string `json:"post_content"`
}

type AnalyzeCombinedRequest struct {
	URL         string `json:"url"`
	PostContent string `json:"post_content"`
}

type AnalyzeResponse struct {
	ScrapedData interface{} `json:"scraped_data,omitempty"`
	Analysis    string      `json:"analysis,omitempty"`
	Error       string      `json:"error,omitempty"`
}

var (
	scraperTableKey string
	groqAPIKey      string
	port            string

	// Mistral via AWS Bedrock
	awsAccessKey   string
	awsSecretKey   string
	awsRegion      string
	mistralModelID string

	// LangChain Tool Service
	toolServiceURL string
)

func main() {
	// Try to load .env from the executable's directory first
	exePath, err := os.Executable()
	if err == nil {
		exeDir := filepath.Dir(exePath)
		envPath := filepath.Join(exeDir, ".env")
		log.Printf("Trying to load .env from: %s", envPath)
		if err := godotenv.Load(envPath); err != nil {
			log.Printf("Failed to load from executable directory: %v", err)
			// Fallback to current directory
			if err := godotenv.Load(); err != nil {
				log.Printf("Failed to load from current directory: %v", err)
				log.Println("Warning: .env file not found in executable directory or current directory")
			} else {
				log.Println(".env loaded from current directory")
			}
		} else {
			log.Println(".env loaded successfully from executable directory")
		}
	} else {
		// Fallback to current directory if we can't get executable path
		if err := godotenv.Load(); err != nil {
			log.Println("Warning: .env file not found")
		}
	}

	scraperTableKey = os.Getenv("SCRAPERTABLE_API_KEY")
	groqAPIKey = os.Getenv("GROQ_API_KEY")
	port = os.Getenv("PORT")
	if port == "" {
		port = "8088"
	}

	// Mistral / Bedrock
	awsAccessKey = os.Getenv("AWS_ACCESS_KEY_ID")
	awsSecretKey = os.Getenv("AWS_SECRET_ACCESS_KEY")
	awsRegion = os.Getenv("AWS_REGION")
	mistralModelID = os.Getenv("MISTRAL_MODEL_ID")
	if mistralModelID == "" {
		mistralModelID = "mistral.mistral-7b-instruct-v0:2"
	}

	// Tool service
	toolServiceURL = os.Getenv("TOOL_SERVICE_URL")
	if toolServiceURL == "" {
		toolServiceURL = "http://localhost:8089"
	}

	http.HandleFunc("/api/social/analyze", corsMiddleware(handleAnalyze))
	http.HandleFunc("/api/social/analyze-post", corsMiddleware(handleAnalyzePost))
	http.HandleFunc("/api/social/analyze-combined", corsMiddleware(handleAnalyzeCombined))
	http.HandleFunc("/api/social/deep-analyze", corsMiddleware(handleDeepAnalyze))
	http.HandleFunc("/api/system/start", corsMiddleware(handleSystemStart))

	fmt.Printf("Social Analyzer Backend starting on :%s\n", port)
	log.Fatal(http.ListenAndServe(":"+port, nil))
}

func handleSystemStart(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	log.Println("Received request to start complete system...")

	// Navigate up one directory to find the bat file
	batPath, err := filepath.Abs("../start_complete_system.bat")
	if err != nil {
		respondWithError(w, fmt.Sprintf("Failed to resolve bat path: %v", err), http.StatusInternalServerError)
		return
	}

	// Start the bat file as a detached process
	cmd := exec.Command("cmd.exe", "/c", "start", "", batPath)
	cmd.Dir = filepath.Dir(batPath)

	err = cmd.Start()
	if err != nil {
		respondWithError(w, fmt.Sprintf("Failed to start system: %v", err), http.StatusInternalServerError)
		return
	}

	w.WriteHeader(http.StatusOK)
	json.NewEncoder(w).Encode(map[string]string{"message": "System startup initiated"})
}

func handleAnalyze(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req AnalyzeRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	if req.URL == "" {
		respondWithError(w, "LinkedIn URL is required", http.StatusBadRequest)
		return
	}

	log.Printf("Analyzing LinkedIn URL: %s", req.URL)

	// 1. Scrape using ScraperTable
	scrapedData, err := scrapeLinkedIn(req.URL)
	if err != nil {
		respondWithError(w, fmt.Sprintf("Scraping failed: %v", err), http.StatusInternalServerError)
		return
	}

	// 2. Analyze using Groq
	analysis, err := analyzeWithGroq(scrapedData)
	if err != nil {
		// We still return scraped data even if analysis fails
		json.NewEncoder(w).Encode(AnalyzeResponse{
			ScrapedData: scrapedData,
			Error:       fmt.Sprintf("Analysis failed: %v", err),
		})
		return
	}

	json.NewEncoder(w).Encode(AnalyzeResponse{
		ScrapedData: scrapedData,
		Analysis:    analysis,
	})
}

func scrapeLinkedIn(profileUrl string) (interface{}, error) {
	if scraperTableKey == "" {
		return nil, fmt.Errorf("SCRAPERTABLE_API_KEY is missing")
	}

	// ScraperTable v3 endpoint
	runURL := "https://v3.scrapetable.com/linkedin/people"

	req, _ := http.NewRequest("GET", runURL, nil)
	q := req.URL.Query()
	q.Add("key", scraperTableKey)
	q.Add("profileUrl", profileUrl)
	q.Add("includeRecentActivity", "true")
	q.Add("includePosts", "true")
	req.URL.RawQuery = q.Encode()

	client := &http.Client{Timeout: 180 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		log.Printf("ScraperTable Error Response: %s", string(body))
		return nil, fmt.Errorf("ScraperTable error: %s", string(body))
	}

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return nil, err
	}

	if success, ok := result["success"].(bool); !ok || !success {
		msg, _ := result["message"].(string)
		return nil, fmt.Errorf("ScraperTable failed: %s", msg)
	}

	return result["person"], nil
}

func analyzeWithGroq(scrapedData interface{}) (string, error) {
	if groqAPIKey == "" || strings.HasPrefix(groqAPIKey, "YOUR_GROQ_API_KEY") {
		return "Analysis feature pending Groq API key.", nil
	}

	dataBytes, _ := json.Marshal(scrapedData)

	prompt := fmt.Sprintf(`### ROLE: FORENSIC AI JUDGE & COGNITIVE ANALYST
            ### MISSION: Perform deep scrutiny of the following LinkedIn profile. 
            Analyze the person's thought process, professional authenticity, and cognitive patterns based on their profile data and recent posts.
            
            ### INSTRUCTIONS:
            1.  **COGNITIVE PROFILE**: Evaluate the depth of their expertise. Is it surface-level buzzword-dropping or deep technical/strategic understanding?
            2.  **THOUGHT PROCESS**: Analyze the "how" behind their posts. Do they show original thinking, or are they re-sharing generic advice? Assess logical depth and abstraction vs. concrete thinking.
            3.  **CONSISTENCY SCORE (0-100)**: How well does their claimed profile (skills, experience) align with the actual content they post?
            4.  **POTENTIAL BIASES**: Identify cognitive biases (e.g., confirmation bias, echo-chamber participation) or specific industry-specific slants.
            5.  **JUDGE VERDICT**: Provide a high-impact final verdict on their professional persona.

            ### OUTPUT FORMAT (MANDATORY):
            THOUGHT PROCESS: [Your internal reasoning as a forensic judge]
            
            COGNITIVE PROFILE: [Depth analysis]
            
            CONSISTENCY SCORE: [Score out of 100 with brief justification]
            
            POTENTIAL BIASES: [Identified biases or "None detected"]
            
            JUDGE VERDICT: [STATUS: Authentic / Influencer / Parroter / Strategic Leader] - [Detailed Summary]
            
            ### DATA:
            %s`, string(dataBytes))

	groqReq := map[string]interface{}{
		"model": "llama-3.3-70b-versatile",
		"messages": []map[string]string{
			{
				"role":    "user",
				"content": prompt,
			},
		},
	}
	groqReqBytes, _ := json.Marshal(groqReq)

	req, _ := http.NewRequest("POST", "https://api.groq.com/openai/v1/chat/completions", bytes.NewBuffer(groqReqBytes))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+groqAPIKey)

	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("Groq API error: %s", string(body))
	}

	var groqRes struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&groqRes); err != nil {
		return "", err
	}

	if len(groqRes.Choices) > 0 {
		return groqRes.Choices[0].Message.Content, nil
	}

	return "Could not generate analysis.", nil
}

func handleAnalyzePost(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req AnalyzePostRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	if req.PostContent == "" {
		respondWithError(w, "Post Content is required", http.StatusBadRequest)
		return
	}

	log.Printf("Analyzing Post Content: %d characters", len(req.PostContent))

	analysis, err := analyzePostWithGroq(req.PostContent)
	if err != nil {
		respondWithError(w, fmt.Sprintf("Analysis failed: %v", err), http.StatusInternalServerError)
		return
	}

	json.NewEncoder(w).Encode(AnalyzeResponse{
		Analysis: analysis,
	})
}

func analyzePostWithGroq(postContent string) (string, error) {
	if groqAPIKey == "" || strings.HasPrefix(groqAPIKey, "YOUR_GROQ_API_KEY") {
		return "Analysis feature pending Groq API key.", nil
	}

	prompt := fmt.Sprintf(`### ROLE: FORENSIC AI JUDGE & COGNITIVE ANALYST
### MISSION: Perform deep scrutiny of the following single LinkedIn post. 
Analyze the person's thought process, intended audience, and hidden motivations behind why they posted this specific text.

### INSTRUCTIONS:
1.  **THOUGHT PROCESS**: Analyze the "how" and "why" behind this post. Do they show original thinking, or are they re-sharing generic advice? Assess logical depth and abstraction vs. concrete thinking.
2.  **TARGET AUDIENCE**: Who are they trying to reach or influence with this post?
3.  **POTENTIAL BIASES**: Identify cognitive biases (e.g., confirmation bias, echo-chamber participation) or specific industry-specific slants present in this post.
4.  **JUDGE VERDICT**: Provide a high-impact final verdict on the authenticity and value of this specific post.

### OUTPUT FORMAT (MANDATORY):
THOUGHT PROCESS: [Your internal reasoning as a forensic judge]

TARGET AUDIENCE: [Who this post is meant for]

POTENTIAL BIASES: [Identified biases or "None detected"]

JUDGE VERDICT: [STATUS: Authentic / Clickbait / Parroting / Strategic Insight] - [Detailed Summary]

### POST CONTENT:
%s`, postContent)

	groqReq := map[string]interface{}{
		"model": "llama-3.3-70b-versatile",
		"messages": []map[string]string{
			{
				"role":    "user",
				"content": prompt,
			},
		},
	}
	groqReqBytes, _ := json.Marshal(groqReq)

	req, _ := http.NewRequest("POST", "https://api.groq.com/openai/v1/chat/completions", bytes.NewBuffer(groqReqBytes))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+groqAPIKey)

	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("Groq API error: %s", string(body))
	}

	var groqRes struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&groqRes); err != nil {
		return "", err
	}

	if len(groqRes.Choices) > 0 {
		return groqRes.Choices[0].Message.Content, nil
	}

	return "Could not generate analysis.", nil
}

func handleAnalyzeCombined(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req AnalyzeCombinedRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	if req.URL == "" || req.PostContent == "" {
		respondWithError(w, "Both LinkedIn URL and Post Content are required", http.StatusBadRequest)
		return
	}

	log.Printf("Analyzing Profile URL: %s & Post Content: %d chars", req.URL, len(req.PostContent))

	// 1. Scrape using ScraperTable
	scrapedData, err := scrapeLinkedIn(req.URL)
	if err != nil {
		respondWithError(w, fmt.Sprintf("Scraping failed: %v", err), http.StatusInternalServerError)
		return
	}

	// 2. Analyze using Groq
	analysis, err := analyzeCombinedWithGroq(scrapedData, req.PostContent)
	if err != nil {
		// Return scraped data even if analysis fails
		json.NewEncoder(w).Encode(AnalyzeResponse{
			ScrapedData: scrapedData,
			Error:       fmt.Sprintf("Analysis failed: %v", err),
		})
		return
	}

	json.NewEncoder(w).Encode(AnalyzeResponse{
		ScrapedData: scrapedData,
		Analysis:    analysis,
	})
}

func analyzeCombinedWithGroq(scrapedData interface{}, postContent string) (string, error) {
	if groqAPIKey == "" || strings.HasPrefix(groqAPIKey, "YOUR_GROQ_API_KEY") {
		return "Analysis feature pending Groq API key.", nil
	}

	dataBytes, _ := json.Marshal(scrapedData)

	prompt := fmt.Sprintf(`### ROLE: FORENSIC AI JUDGE & COGNITIVE ANALYST
	### MISSION: Perform deep scrutiny of a specific LinkedIn post contextually against the author's overall profile data.
	Determine if the post is authentic to the author's background, or if it contradicts their stated experience, seems ghostwritten, or is simply engagement bait.

	### INSTRUCTIONS:
	1.  **PROFILE ALIGNMENT**: Compare the post's tone, expertise level, and subject matter with the user's historical profile data. Does it match their career trajectory?
	2.  **THOUGHT PROCESS**: Analyze the "how" and "why" behind this post given *who* they are. Is this profound original thinking from an expert, or generic advice from a junior?
	3.  **CONSISTENCY SCORE (0-100)**: Quantify how consistent the post is with their overall profile (100 = perfectly aligned/authentic, low score = completely out of character/plagiarized).
	4.  **POTENTIAL BIASES**: Identify cognitive biases (e.g., confirmation bias, Dunning-Kruger) or industry-specific slants.
	5.  **JUDGE VERDICT**: High-impact final verdict on the authenticity of the post in context of the author.
	6.  **HIRING INTELLIGENCE BRIEF**: For each field, provide a concise summary sentence followed by 2-3 bullet points with supporting evidence, examples, or specific technologies/domains. Avoid long paragraphs.

	### OUTPUT FORMAT (MANDATORY):
	PROFILE ALIGNMENT: [Details on how well the post matches the profile data]

	THOUGHT PROCESS: [Your internal reasoning as a forensic judge]

	CONSISTENCY SCORE: [Score out of 100 with brief justification]

	POTENTIAL BIASES: [Identified biases or "None detected"]

	JUDGE VERDICT: [STATUS: Authentic / Ghostwritten / Parroting / Out of Context] - [Detailed Summary]

	HIRING INTELLIGENCE BRIEF:
	ROLE FIT ASSESSMENT: [Short summary sentence. Then 2-3 bullet points with specific roles, seniority, and technology/domain fit.]
	TOP STRENGTHS FOR EMPLOYERS: [Short summary sentence. Then 2-3 bullet points with tangible skills, technical/behavioral strengths, and evidence.]
	SKILL GAPS / RED FLAGS: [Short summary sentence. Then 2-3 bullet points with observable gaps, inconsistencies, or concerns, with examples.]
	COMMUNICATION STYLE IN WORKPLACE: [Short summary sentence. Then 2-3 bullet points with examples from posts or profile.]
	LEADERSHIP POTENTIAL: [Short summary sentence. Then 2-3 bullet points with justification and evidence.]
	CULTURE FIT: [Short summary sentence. Then 2-3 bullet points with reasoning.]
	IDEAL EMPLOYER PROFILE: [Short summary sentence. Then 2-3 bullet points with ideal company size, industry, and team dynamic.]
	HIRE RECOMMENDATION: [Short summary sentence. Then 2-3 bullet points with clear, evidence-based rationale.]

	### POST CONTENT AND PROFILE DATA:
	---- PROFILE DATA ----
	%s

	---- POST CONTENT TO SCRUTINIZE ----
	%s`, string(dataBytes), postContent)

	groqReq := map[string]interface{}{
		"model": "llama-3.3-70b-versatile",
		"messages": []map[string]string{
			{
				"role":    "user",
				"content": prompt,
			},
		},
	}
	groqReqBytes, _ := json.Marshal(groqReq)

	req, _ := http.NewRequest("POST", "https://api.groq.com/openai/v1/chat/completions", bytes.NewBuffer(groqReqBytes))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+groqAPIKey)

	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("Groq API error: %s", string(body))
	}

	var groqRes struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&groqRes); err != nil {
		return "", err
	}

	if len(groqRes.Choices) > 0 {
		return groqRes.Choices[0].Message.Content, nil
	}

	return "Could not generate analysis.", nil
}

func respondWithError(w http.ResponseWriter, msg string, code int) {
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(AnalyzeResponse{Error: msg})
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

// ─── MISTRAL VIA AWS BEDROCK ──────────────────────────────────────────────────

func callMistralBedrock(prompt string) (string, error) {
	if awsAccessKey == "" || awsSecretKey == "" || awsRegion == "" {
		return "", fmt.Errorf("AWS credentials missing — cannot call Mistral Bedrock")
	}

	ctx := context.Background()

	cfg, err := config.LoadDefaultConfig(ctx,
		config.WithRegion(awsRegion),
		config.WithCredentialsProvider(credentials.NewStaticCredentialsProvider(
			awsAccessKey, awsSecretKey, "",
		)),
	)
	if err != nil {
		return "", fmt.Errorf("AWS config error: %v", err)
	}

	client := bedrockruntime.NewFromConfig(cfg)

	// Mistral 7B Instruct prompt format
	mistralPrompt := fmt.Sprintf("<s>[INST] %s [/INST]", prompt)

	requestBody, _ := json.Marshal(map[string]interface{}{
		"prompt":      mistralPrompt,
		"max_tokens":  2048,
		"temperature": 0.7,
		"top_p":       0.9,
	})

	output, err := client.InvokeModel(ctx, &bedrockruntime.InvokeModelInput{
		ModelId:     aws.String(mistralModelID),
		ContentType: aws.String("application/json"),
		Accept:      aws.String("application/json"),
		Body:        requestBody,
	})
	if err != nil {
		return "", fmt.Errorf("Bedrock invoke error: %v", err)
	}

	var result struct {
		Outputs []struct {
			Text       string `json:"text"`
			StopReason string `json:"stop_reason"`
		} `json:"outputs"`
	}
	if err := json.Unmarshal(output.Body, &result); err != nil {
		return "", fmt.Errorf("Bedrock response parse error: %v", err)
	}

	if len(result.Outputs) > 0 {
		return strings.TrimSpace(result.Outputs[0].Text), nil
	}
	return "No output from Mistral.", nil
}

// ─── TOOL SERVICE ENRICHMENT ──────────────────────────────────────────────────

type toolEnrichRequest struct {
	URL         string `json:"url"`
	PostContent string `json:"post_content"`
}

type toolEnrichResponse struct {
	EnrichedContext string   `json:"enriched_context"`
	SourcesUsed     []string `json:"sources_used"`
}

func fetchEnrichedContext(url, postContent string) (string, []string, error) {
	payload, _ := json.Marshal(toolEnrichRequest{URL: url, PostContent: postContent})

	client := &http.Client{Timeout: 45 * time.Second}
	resp, err := client.Post(toolServiceURL+"/enrich", "application/json", bytes.NewBuffer(payload))
	if err != nil {
		log.Printf("Tool service unavailable (%v) — proceeding without enrichment", err)
		return "[Tool service offline — no external context available]", []string{}, nil
	}
	defer resp.Body.Close()

	var result toolEnrichResponse
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "[Tool service parse error]", []string{}, nil
	}
	return result.EnrichedContext, result.SourcesUsed, nil
}

// ─── 5-AGENT DEEP PIPELINE ────────────────────────────────────────────────────

type DeepAnalyzeRequest struct {
	URL         string `json:"url"`
	PostContent string `json:"post_content"`
}

type DeepAnalyzeResponse struct {
	EnrichedContext string        `json:"enriched_context"`
	SourcesUsed     []string      `json:"sources_used"`
	AgentChain      []AgentResult `json:"agent_chain"`
	FinalVerdict    string        `json:"final_verdict"`
	Error           string        `json:"error,omitempty"`
}

func runDeepAgentPipeline(url, postContent, scrapedJSON, enrichedContext string) ([]AgentResult, string, error) {
	var results []AgentResult
	// cumulative context passed from each agent to the next
	cumulativeCtx := ""

	type agentDef struct {
		num   int
		name  string
		model string // "groq" | "mistral"
		build func() string
	}

	agents := []agentDef{
		{
			num: 1, name: "Extractor", model: "groq",
			build: func() string {
				return buildExtractorPrompt(postContent, scrapedJSON, enrichedContext)
			},
		},
		{
			num: 2, name: "Psycho-Profiler", model: "mistral",
			build: func() string {
				return buildProfilerPrompt(postContent, enrichedContext, cumulativeCtx)
			},
		},
		{
			num: 3, name: "Bias Detector", model: "groq",
			build: func() string {
				return buildBiasPrompt(postContent, enrichedContext, cumulativeCtx)
			},
		},
		{
			num: 4, name: "Pattern Analyst", model: "mistral",
			build: func() string {
				return buildPatternPrompt(postContent, enrichedContext, cumulativeCtx)
			},
		},
		{
			num: 5, name: "Synthesis Judge", model: "groq",
			build: func() string {
				return buildSynthesisPrompt(postContent, enrichedContext, cumulativeCtx)
			},
		},
	}

	for _, agent := range agents {
		prompt := agent.build()

		var output string
		var err error

		log.Printf("Running Agent %d (%s) via %s...", agent.num, agent.name, strings.ToUpper(agent.model))

		if agent.model == "groq" {
			output, err = callGroqWithPrompt(prompt)
		} else {
			output, err = callMistralBedrock(prompt)
		}

		if err != nil {
			log.Printf("Agent %d error: %v — falling back to Groq", agent.num, err)
			output, err = callGroqWithPrompt(prompt)
			if err != nil {
				output = fmt.Sprintf("[Agent %d failed: %v]", agent.num, err)
			}
		}

		modelLabel := "Groq · Llama 3.3-70b"
		if agent.model == "mistral" {
			modelLabel = "Mistral 7B · AWS Bedrock"
		}

		results = append(results, AgentResult{
			AgentNum:  agent.num,
			AgentName: agent.name,
			Model:     modelLabel,
			Output:    output,
		})

		// Accumulate context for next agent
		cumulativeCtx += fmt.Sprintf("\n\n=== Agent %d: %s ===\n%s", agent.num, agent.name, output)
	}

	finalVerdict := ""
	if len(results) > 0 {
		finalVerdict = results[len(results)-1].Output
	}

	return results, finalVerdict, nil
}

// callGroqWithPrompt wraps existing Groq infrastructure for use by the agent pipeline
func callGroqWithPrompt(prompt string) (string, error) {
	if groqAPIKey == "" {
		return "", fmt.Errorf("GROQ_API_KEY is missing")
	}

	groqReq := map[string]interface{}{
		"model": "llama-3.3-70b-versatile",
		"messages": []map[string]string{
			{"role": "user", "content": prompt},
		},
		"max_tokens": 2048,
	}
	groqReqBytes, _ := json.Marshal(groqReq)

	req, _ := http.NewRequest("POST", "https://api.groq.com/openai/v1/chat/completions", bytes.NewBuffer(groqReqBytes))
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+groqAPIKey)

	client := &http.Client{Timeout: 60 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("Groq error: %s", string(body))
	}

	var groqRes struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&groqRes); err != nil {
		return "", err
	}
	if len(groqRes.Choices) > 0 {
		return groqRes.Choices[0].Message.Content, nil
	}
	return "No output from Groq.", nil
}

// ─── HANDLER: /api/social/deep-analyze ───────────────────────────────────────

func handleDeepAnalyze(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req DeepAnalyzeRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		respondWithError(w, "Invalid request body", http.StatusBadRequest)
		return
	}

	if req.URL == "" || req.PostContent == "" {
		respondWithError(w, "Both url and post_content are required", http.StatusBadRequest)
		return
	}

	log.Printf("Deep Agent Analysis: URL=%s | Post=%d chars", req.URL, len(req.PostContent))

	// Step 1: Scrape LinkedIn profile for context
	scrapedData, err := scrapeLinkedIn(req.URL)
	scrapedJSON := "{}"
	if err != nil {
		log.Printf("Scraping failed (proceeding without profile data): %v", err)
	} else {
		scrapedBytes, _ := json.Marshal(scrapedData)
		scrapedJSON = string(scrapedBytes)
	}

	// Step 2: Fetch enriched world context via LangChain tool service
	enrichedContext, sourcesUsed, _ := fetchEnrichedContext(req.URL, req.PostContent)

	// Step 3: Run the 5-agent pipeline
	agentChain, finalVerdict, pipelineErr := runDeepAgentPipeline(req.URL, req.PostContent, scrapedJSON, enrichedContext)
	if pipelineErr != nil {
		respondWithError(w, fmt.Sprintf("Pipeline error: %v", pipelineErr), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(DeepAnalyzeResponse{
		EnrichedContext: enrichedContext,
		SourcesUsed:     sourcesUsed,
		AgentChain:      agentChain,
		FinalVerdict:    finalVerdict,
	})
}

// ─── AGENT CORE TYPES & PROMPTS ──────────────────────────────────────────────

// AgentResult holds the output of a single agent in the pipeline
type AgentResult struct {
	AgentNum  int    `json:"agent_num"`
	AgentName string `json:"agent_name"`
	Model     string `json:"model"`
	Output    string `json:"output"`
}

// buildExtractorPrompt extracts raw themes, vocabulary, emotional tone from posts + enriched world context
func buildExtractorPrompt(postContent, scrapedJSON, enrichedContext string) string {
	return fmt.Sprintf(`### ROLE: INTELLIGENCE EXTRACTION AGENT
### YOUR JOB: You are the first agent in a 5-stage deep psychological profiling pipeline.
Your only task is raw EXTRACTION — do not judge, do not synthesize. Just extract precisely.
**CRITICAL INSTRUCTION**: Keep your responses extremely crisp, short, and concise. Use bullet points or single short sentences.

### EXTERNAL WORLD CONTEXT (from Wikipedia, YouTube, DuckDuckGo, News):
%s

### LINKEDIN POST CONTENT:
%s

### SCRAPED PROFILE DATA (JSON):
%s

### EXTRACT THE FOLLOWING (be extremely precise and brief):

DOMINANT THEMES: [Comma-separated list of top 3 themes]

KEY VOCABULARY: [Comma-separated list of key jargon/buzzwords]

EMOTIONAL TONE DISTRIBUTION: [One short sentence summarizing the tone]

TOPIC BREADTH: [One short sentence summarizing focus]

EXTERNAL CONTEXT ALIGNMENT: [One short sentence: aligns or contradicts]

NOTABLE OMISSIONS: [One short sentence]`,
		enrichedContext, postContent, scrapedJSON)
}

// buildProfilerPrompt maps thinking style, knowledge depth, and communication pattern
func buildProfilerPrompt(postContent, enrichedContext, prevOutput string) string {
	return fmt.Sprintf(`### ROLE: COGNITIVE PROFILING AGENT (Agent 2 of 5)
### YOUR JOB: Perform deep cognitive and psychological profiling of the individual.
**CRITICAL INSTRUCTION**: Keep your responses extremely crisp, short, and concise. Use bullet points or single short sentences. Limit output to only the most important details.

### EXTERNAL WORLD CONTEXT:
%s

### AGENT 1 (EXTRACTOR) OUTPUT:
%s

### ORIGINAL POST CONTENT:
%s

### PROFILE THE FOLLOWING (keep it brief):

THINKING STYLE: [One short sentence summarizing style]

KNOWLEDGE DEPTH: [One short sentence]

COMMUNICATION ARCHETYPE: [One word or short phrase]

INTELLECTUAL HONESTY: [One short sentence]

SELF-PRESENTATION STRATEGY: [One short sentence]

COGNITIVE SOPHISTICATION SCORE: [Score out of 10 and 1-line justification]`,
		enrichedContext, prevOutput, postContent)
}

// buildBiasPrompt identifies cognitive biases, echo-chambers, tribal signals
func buildBiasPrompt(postContent, enrichedContext, prevOutputs string) string {
	return fmt.Sprintf(`### ROLE: COGNITIVE BIAS DETECTION AGENT (Agent 3 of 5)
### YOUR JOB: Act as a neutral bias auditor. You are ruthlessly objective.
**CRITICAL INSTRUCTION**: Keep your responses extremely crisp, short, and concise. Use bullet points or single short sentences.

### EXTERNAL WORLD CONTEXT:
%s

### PREVIOUS AGENT ANALYSIS (Extraction + Profile):
%s

### ORIGINAL POST CONTENT:
%s

### DETECT THE FOLLOWING (keep it brief):

COGNITIVE BIASES: [Mention only present biases with a 3-5 word evidence summary for each]

ECHO CHAMBER PARTICIPATION: [One short sentence]

TRIBAL SIGNALING: [One short sentence]

CRITICAL THINKING INDICATORS: [One short sentence]

OVERALL BIAS SCORE: [High/Medium/Low with 1-line explanation]`,
		enrichedContext, prevOutputs, postContent)
}

// buildPatternPrompt behavioral patterns, idea evolution, consistency with external world knowledge
func buildPatternPrompt(postContent, enrichedContext, prevOutputs string) string {
	return fmt.Sprintf(`### ROLE: BEHAVIORAL PATTERN ANALYSIS AGENT (Agent 4 of 5)
### YOUR JOB: Analyze macro-level behavioral patterns and idea evolution.
**CRITICAL INSTRUCTION**: Keep your responses extremely crisp, short, and concise. Use bullet points or single short sentences.

### EXTERNAL WORLD CONTEXT (Wikipedia, YouTube, DuckDuckGo, News):
%s

### PREVIOUS AGENT ANALYSES (Extraction + Profile + Bias):
%s

### ORIGINAL POST CONTENT:
%s

### ANALYZE THE FOLLOWING (keep it brief):

CONTENT EVOLUTION: [One short sentence]

CLAIM vs. REALITY CHECK: [One short sentence on matches/mismatches]

INFLUENCE PATTERN: [One short sentence]

CONSISTENCY INDEX: [Score out of 100 with 1-line justification]

MANIPULATION MARKERS: [One short sentence or "None"]

AUTHENTICITY MARKERS: [One short sentence]

PREDICTIVE PATTERN: [One short sentence]`,
		enrichedContext, prevOutputs, postContent)
}

// buildSynthesisPrompt final integrated verdict synthesizing all 4 previous agents
func buildSynthesisPrompt(postContent, enrichedContext, prevOutputs string) string {
	return fmt.Sprintf(`### ROLE: SYNTHESIS JUDGE AGENT (Agent 5 of 5 — FINAL VERDICT)
	### YOUR JOB: Synthesize all 4 agent analyses into one definitive psychological profile.
	**CRITICAL INSTRUCTION**: For the HIRING INTELLIGENCE BRIEF, provide a concise summary sentence for each field, followed by 2-3 bullet points with supporting evidence, examples, or specific technologies/domains. Avoid long paragraphs.

	### EXTERNAL WORLD CONTEXT:
	%s

	### ALL PREVIOUS AGENT ANALYSES:
	%s

	### ORIGINAL POST CONTENT:
	%s

	### DELIVER THE FINAL INTEGRATED REPORT:

	EXECUTIVE SUMMARY: [1-2 short, impactful sentences]

	OVERALL THOUGHT PROCESS: [1-2 short sentences]

	STRENGTHS: [2-3 brief bullet points]

	WEAKNESSES: [2-3 brief bullet points]

	CREDIBILITY SCORE: [Score 0-100 and a 5-word explanation]

	VERDICT: [STATUS: AUTHENTIC EXPERT / STRATEGIC INFLUENCER / SURFACE-LEVEL CURATOR / GHOST-WRITTEN / MISLEADING AUTHORITY]

	FINAL STATEMENT: [One powerful, definitive sentence summarizing their intellectual identity]

	HIRING INTELLIGENCE BRIEF:
	ROLE FIT ASSESSMENT: [Short summary sentence. Then 2-3 bullet points with specific roles, seniority, and technology/domain fit.]
	TOP STRENGTHS FOR EMPLOYERS: [Short summary sentence. Then 2-3 bullet points with tangible skills, technical/behavioral strengths, and evidence.]
	SKILL GAPS / RED FLAGS: [Short summary sentence. Then 2-3 bullet points with observable gaps, inconsistencies, or concerns, with examples.]
	COMMUNICATION STYLE IN WORKPLACE: [Short summary sentence. Then 2-3 bullet points with examples from posts or profile.]
	LEADERSHIP POTENTIAL: [Short summary sentence. Then 2-3 bullet points with justification and evidence.]
	CULTURE FIT: [Short summary sentence. Then 2-3 bullet points with reasoning.]
	IDEAL EMPLOYER PROFILE: [Short summary sentence. Then 2-3 bullet points with ideal company size, industry, and team dynamic.]
	HIRE RECOMMENDATION: [Short summary sentence. Then 2-3 bullet points with clear, evidence-based rationale.]
	`,
		enrichedContext, prevOutputs, postContent)
}
