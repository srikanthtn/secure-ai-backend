/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        main_pipeline_fixed.go
 * DESCRIPTION: Verification simulation using the production apiprotection module.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package main

import (
	"fmt"
	"time"

	apiprotection "llm-watermarking/api-protection"
	"llm-watermarking/watermark"
)

func main() {
	fmt.Println("--- 🛡️  AI Watermarking System: API Protection Pipeline Simulator ---")
	fmt.Println("Scenario: Simulating batch detection across multiple client requests.")
	fmt.Println("----------------------------------------------------------------------")

	config := apiprotection.DefaultConfig()
	config.SecretKey = []byte("ai-security-expert-key")
	config.ZScoreThreshold = 2.0  // Focus on sensitive detection
	config.MinDetectLength = 10   // Allow detection on short samples for simulation
	config.ClientSpecific = false // Disable client-specific to match the simple generator

	corpus := "artificial intelligence is a branch of computer science aims to create machines behavior"
	tokenizer := watermark.NewSimpleTokenizer(corpus)
	vocabSize := tokenizer.VocabSize()

	// 1. Initialize API Protection Components
	_, _ = apiprotection.NewAPIWatermarker(config, vocabSize)
	detector := apiprotection.NewDetectionEngine(config, vocabSize)

	// 2. Setup Generator (to simulate a watermarked response stream)
	model := watermark.NewStatisticalModel(corpus, tokenizer)
	wmEngine := &watermark.Engine{
		Model:       model,
		Watermarker: watermark.NewKGWWatermarker(config.SecretKey, config.Gamma, config.Delta),
		Sampler:     watermark.NewStandardSampler(),
	}

	clientID := "suspect-user-88"
	var allSamples [][]int

	// 3. Simulate a stream of 30 small responses (15 tokens each)
	for i := 1; i <= 30; i++ {
		tokens := wmEngine.Generate([]byte{byte(tokenizer.GetID("behavior"))}, 15)
		allSamples = append(allSamples, tokens)

		if i%10 == 0 {
			// Perform batch detection on accumulated samples
			res, _ := detector.BatchDetect(allSamples, clientID)
			fmt.Printf("[Update %02d] Samples: %d | Total Tokens: %d | Aggregate Z-Score: %.2f | Watermarked: %v\n",
				i, len(allSamples), res.TokenCount, res.ZScore, res.IsWatermarked)
		}

		time.Sleep(30 * time.Millisecond)
	}

	fmt.Println("\nSimulation Complete.")
}
