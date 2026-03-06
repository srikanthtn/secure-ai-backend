package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
)

type OllamaRequest struct {
	Model   string                 `json:"model"`
	Prompt  string                 `json:"prompt"`
	Stream  bool                   `json:"stream"`
	Options map[string]interface{} `json:"options"`
}

type OllamaResponse struct {
	Response string `json:"response"`
	Done     bool   `json:"done"`
}

type OllamaClient struct {
	BaseURL string
	Model   string
}

func NewOllamaClient(baseURL, model string) *OllamaClient {
	if baseURL == "" {
		baseURL = "http://localhost:11434"
	}
	return &OllamaClient{
		BaseURL: baseURL,
		Model:   model,
	}
}

func (c *OllamaClient) GenerateStream(prompt string, maxTokens int) (io.ReadCloser, error) {
	url := fmt.Sprintf("%s/api/generate", c.BaseURL)
	
	reqBody := OllamaRequest{
		Model:  c.Model,
		Prompt: prompt,
		Stream: true,
		Options: map[string]interface{}{
			"num_predict": maxTokens,
		},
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

	client := &http.Client{}
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		return nil, fmt.Errorf("ollama error: %s", string(body))
	}

	// Transform Ollama NDJSON to the frontend's expected format
	pr, pw := io.Pipe()
	
	go func() {
		defer resp.Body.Close()
		defer pw.Close()

		scanner := bufio.NewScanner(resp.Body)
		for scanner.Scan() {
			var oResp OllamaResponse
			if err := json.Unmarshal(scanner.Bytes(), &oResp); err != nil {
				continue
			}

			if oResp.Response != "" {
				wrapped := map[string]string{"response": oResp.Response}
				jsonData, _ := json.Marshal(wrapped)
				pw.Write(append(jsonData, '\n'))
			}
		}
	}()

	return pr, nil
}
