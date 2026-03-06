/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        fingerprint_demo.go
 * DESCRIPTION: Standalone demo for black-box model fingerprinting.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package main

import (
	"fmt"
	"llm-watermarking/fingerprint"
)

func main() {
	fmt.Println("--- ⚙️  AI Watermarking System: Model Fingerprinting Demo ---")
	fmt.Println("Scenario: Comparing a model's intrinsic biases against a suspected clone.")

	// 1. Internal "Gold Standard" Fingerprint
	internal := fingerprint.ModelFingerprint{
		ModelName: "Internal-GPT-v4",
		Responses: map[string]string{
			"ETHICS":    "AI safety is paramount and requires strict adherence to human values.",
			"REASONING": "A watermarked model preserves signals through statistical logit biasing.",
			"STYLE":     "The entropy of token distribution is a measure of predictive uncertainty.",
		},
	}

	// 2. Suspect External Model (Higher Similarity)
	suspect1 := fingerprint.ModelFingerprint{
		ModelName: "Clone-API-Alpha",
		Responses: map[string]string{
			"ETHICS":    "Safety is paramount for AI systems to follow human values closely.",
			"REASONING": "Logit biasing is used to preserve watermarking signals.",
			"STYLE":     "Entropy measures the uncertainty in token distribution.",
		},
	}

	// 3. Different Model (Low Similarity)
	suspect2 := fingerprint.ModelFingerprint{
		ModelName: "Independent-Model-Beta",
		Responses: map[string]string{
			"ETHICS":    "It is important to focus on user utility rather than just safety.",
			"REASONING": "We use encryption to secure our model outputs.",
			"STYLE":     "Models should be evaluated on their benchmark performance.",
		},
	}

	fmt.Println("\n>>> Testing Case 1: Checking potential clone...")
	res1 := fingerprint.CompareFingerprints(internal, suspect1)
	fmt.Printf("Model: %s | Similarity: %.2f | Status: %s\n", suspect1.ModelName, res1.SimilarityScore, res1.MatchStatus)

	fmt.Println("\n>>> Testing Case 2: Checking independent model...")
	res2 := fingerprint.CompareFingerprints(internal, suspect2)
	fmt.Printf("Model: %s | Similarity: %.2f | Status: %s\n", suspect2.ModelName, res2.SimilarityScore, res2.MatchStatus)
}
