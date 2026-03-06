/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/engine.go
 * DESCRIPTION: Orchestration engine for watermarked text generation.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.0.1
 * =================================================================================
 */

package watermark

import (
	"llm-redteam-lab/backend/pkg/watermarking/core"
)

// ---------------------------------------------------------------------------------
// GENERATION ENGINE
// ---------------------------------------------------------------------------------

// Engine orchestrates the generation process using provided strategies.
// Navigation: Uses Dependency Injection for Model, Watermarker, and Sampler.
type Engine struct {
	Model       core.Model       // The LLM backend (or mock)
	Watermarker core.Watermarker // The biasing strategy (optional)
	Sampler     core.Sampler     // The token selection strategy
}

// Generate produces a sequence of token IDs based on the provided parameters.
// Parameters:
//
//	initialContext - The starting sequence hash or token.
//	length         - Number of tokens to generate.
//
// Returns:
//
//	[]int - A slice of generated token identifiers.
func (e *Engine) Generate(initialContext []byte, length int) []int {
	tokens := make([]int, length)
	currentContext := initialContext

	for i := 0; i < length; i++ {
		// 1. Retrieve raw logits from the model layer
		logits := e.Model.GetLogits(currentContext)

		// 2. Apply watermark biasing if strategy is provided
		if e.Watermarker != nil {
			e.Watermarker.ApplyBias(logits, currentContext)
		}

		// 3. Selection of the next token via sampling strategy
		token := e.Sampler.Sample(logits)
		tokens[i] = token

		// 4. Update autoregressive context (KGW uses previous token as seed)
		currentContext = []byte{byte(token)}
	}
	return tokens
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------

