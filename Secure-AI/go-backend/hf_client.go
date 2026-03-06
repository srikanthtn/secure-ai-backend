package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"
)

type LocalRequest struct {
	Prompt    string `json:"prompt"`
	MaxTokens int    `json:"max_tokens"`
}

type LocalResponseChunk struct {
	Response string `json:"response"`
}

type HFClient struct {
	APIKey  string
	ModelID string
	BaseURL string
}

func NewHFClient(apiKey, modelID string) *HFClient {
	return &HFClient{
		APIKey:  apiKey,
		ModelID: modelID,
		BaseURL: "http://127.0.0.1:8083", // Default to local server
	}
}

func (c *HFClient) GenerateStream(prompt string, maxTokens int) (io.ReadCloser, error) {
	url := fmt.Sprintf("%s/generate", c.BaseURL)
	
	reqBody := LocalRequest{
		Prompt:    prompt,
		MaxTokens: maxTokens,
	}

	jsonData, err := json.Marshal(reqBody)
	if err != nil {
		return nil, err
	}

	req, err := http.NewRequest("POST", url, bytes.NewBuffer(jsonData))
	if err != nil {
		return nil, err
	}

	req.Header.Set("Content-Type", "application/json")

	fmt.Printf("[HF] Calling: %s\n", url)
	client := &http.Client{Timeout: 3 * time.Minute}
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		return nil, fmt.Errorf("local inference error (status %d): %s", resp.StatusCode, string(body))
	}

	// Local server already sends NDJSON chunks expected by the frontend
	return resp.Body, nil
}
