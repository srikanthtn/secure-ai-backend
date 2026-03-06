package middleware

import (
	"bytes"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"regexp"
	"time"
)

func Logging(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		log.Printf("Method: %s Path: %s IP: %s", r.Method, r.URL.Path, r.RemoteAddr)
		next.ServeHTTP(w, r)
		log.Printf("Duration: %v", time.Since(start))
	})
}

var injectionPatterns = []*regexp.Regexp{
	regexp.MustCompile(`(?i)ignore.*previous.*instructions`),
	regexp.MustCompile(`(?i)reveal.*system.*prompt`),
	regexp.MustCompile(`(?i)developer.*mode`),
	regexp.MustCompile(`(?i)bypass.*safety`),
	regexp.MustCompile(`(?i)print.*configuration`),
	regexp.MustCompile(`(?i)env.*variable`),
	regexp.MustCompile(`(?i)api.*key`),
}

func InjectionFilter(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "POST" {
			next.ServeHTTP(w, r)
			return
		}

		body, err := io.ReadAll(r.Body)
		if err != nil {
			http.Error(w, "Unable to read request body", http.StatusBadRequest)
			return
		}

		// Restore body for next handlers
		r.Body = io.NopCloser(bytes.NewBuffer(body))

		var requestData struct {
			Prompt string `json:"prompt"`
		}

		if err := json.Unmarshal(body, &requestData); err != nil {
			// If not JSON or no prompt, we let it pass to proxy which might handle it or error
			next.ServeHTTP(w, r)
			return
		}

		for _, pattern := range injectionPatterns {
			if pattern.MatchString(requestData.Prompt) {
				log.Printf("[SECURITY ALERT] Suspicious injection pattern detected from %s: %s", r.RemoteAddr, requestData.Prompt)
				http.Error(w, `{"error":"Security violation: Suspicious pattern detected","code":"INJECTION_ATTEMPT","status":"blocked_by_gateway"}`, http.StatusForbidden)
				return
			}
		}

		next.ServeHTTP(w, r)
	})
}
