package proxy

import (
	"bytes"
	"io"
	"log"
	"net/http"
	"os"
)

func ForwardToSecurityService(w http.ResponseWriter, r *http.Request) {
	securityServiceURL := os.Getenv("SECURITY_SERVICE_URL")
	if securityServiceURL == "" {
		securityServiceURL = "http://localhost:8000"
	}

	fullURL := securityServiceURL + "/api/v1/secure-prompt"

	// Read original body
	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, "Error reading request body", http.StatusInternalServerError)
		return
	}

	// Create new request
	proxyReq, err := http.NewRequest(r.Method, fullURL, bytes.NewBuffer(body))
	if err != nil {
		http.Error(w, "Error creating proxy request", http.StatusInternalServerError)
		return
	}

	// Copy headers
	for name, values := range r.Header {
		for _, value := range values {
			proxyReq.Header.Add(name, value)
		}
	}
	
	// Add internal auth token
	proxyReq.Header.Set("X-Internal-Token", os.Getenv("AUTH_TOKEN"))

	client := &http.Client{}
	resp, err := client.Do(proxyReq)
	if err != nil {
		log.Printf("Proxy error: %v", err)
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusServiceUnavailable)
		w.Write([]byte(`{"error":"Security service unavailable","status":"system_error"}`))
		return
	}
	defer resp.Body.Close()

	// Copy response headers
	for name, values := range resp.Header {
		for _, value := range values {
			w.Header().Add(name, value)
		}
	}
	w.WriteHeader(resp.StatusCode)

	// Copy response body
	io.Copy(w, resp.Body)
}
