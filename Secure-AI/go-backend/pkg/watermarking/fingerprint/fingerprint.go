/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        fingerprint.go
 * DESCRIPTION: Logic for black-box model fingerprinting via query-based probing.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package fingerprint

// ModelFingerprint represents a model's characteristic responses to specific probes.
type ModelFingerprint struct {
	ModelName string
	Responses map[string]string // ProbeID -> Response snippet
}

// FingerprintResult contains the similarity analysis between two fingerprints.
type FingerprintResult struct {
	SimilarityScore float64 // 0.0 to 1.0 (1.0 = identical)
	MatchStatus     string
}

// Collector defines an interface for getting responses from a model (API or Internal)
type Collector interface {
	GetTokenDistribution(probe string) map[int]float64
	GetResponse(probe string) string
}

// CompareFingerprints compares two fingerprints and returns a similarity score.
// For this black-box implementation, we use a string-based edit distance or overlap.
func CompareFingerprints(f1, f2 ModelFingerprint) FingerprintResult {
	if len(f1.Responses) == 0 || len(f2.Responses) == 0 {
		return FingerprintResult{0, "INSUFFICIENT_DATA"}
	}

	totalOverlap := 0.0
	probesChecked := 0

	for id, r1 := range f1.Responses {
		if r2, ok := f2.Responses[id]; ok {
			score := calculateStringSimilarity(r1, r2)
			totalOverlap += score
			probesChecked++
		}
	}

	if probesChecked == 0 {
		return FingerprintResult{0, "NO_PROBE_OVERLAP"}
	}

	finalScore := totalOverlap / float64(probesChecked)
	status := "UNKNOWN"
	if finalScore > 0.85 {
		status = "MATCH (Extracted Model Detected)"
	} else if finalScore > 0.5 {
		status = "SIMILAR (Related Architecture)"
	} else {
		status = "DIFFERENT"
	}

	return FingerprintResult{finalScore, status}
}

// Simple Jaccard similarity between words for black-box fingerprinting
func calculateStringSimilarity(s1, s2 string) float64 {
	w1 := getWordSet(s1)
	w2 := getWordSet(s2)

	intersection := 0
	for w := range w1 {
		if _, ok := w2[w]; ok {
			intersection++
		}
	}

	union := len(w1) + len(w2) - intersection
	if union == 0 {
		return 0
	}
	return float64(intersection) / float64(union)
}

func getWordSet(s string) map[string]struct{} {
	words := make(map[string]struct{})
	for _, w := range splitWords(s) {
		if len(w) > 2 {
			words[stringsToLower(w)] = struct{}{}
		}
	}
	return words
}

func stringsToLower(s string) string {
	// Simple manual lowercase for system portability
	res := ""
	for _, r := range s {
		if r >= 'A' && r <= 'Z' {
			res += string(r + 32)
		} else {
			res += string(r)
		}
	}
	return res
}

func splitWords(s string) []string {
	// Simple split without full punctuation analysis
	f := func(c rune) bool {
		return c == ' ' || c == ',' || c == '.' || c == '!' || c == '?' || c == '\n'
	}

	// Manual split logic to avoid dependancy issues in simple environments
	var result []string
	start := -1
	for i, r := range s {
		if !f(r) {
			if start == -1 {
				start = i
			}
		} else {
			if start != -1 {
				result = append(result, s[start:i])
				start = -1
			}
		}
	}
	if start != -1 {
		result = append(result, s[start:])
	}
	return result
}
