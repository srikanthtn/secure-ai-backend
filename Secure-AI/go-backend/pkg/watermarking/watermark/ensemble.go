/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/ensemble.go
 * DESCRIPTION: Multi-strategy ensemble watermarking implementation.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package watermark

import (
	"llm-redteam-lab/backend/pkg/watermarking/core"
)

// ---------------------------------------------------------------------------------
// ENSEMBLE ENGINE
// ---------------------------------------------------------------------------------

// EnsembleWatermarker wraps multiple watermarking strategies.
// It applies each strategy's bias to the logits in sequence.
type EnsembleWatermarker struct {
	Strategies []core.Watermarker
}

// NewEnsembleWatermarker creates a new ensemble instance with provided strategies.
func NewEnsembleWatermarker(strategies ...core.Watermarker) *EnsembleWatermarker {
	return &EnsembleWatermarker{
		Strategies: strategies,
	}
}

// ApplyBias iterates through all nested strategies and applies their unique bias.
// This creates a multi-layered watermark that is more resilient to specific attacks.
func (e *EnsembleWatermarker) ApplyBias(logits []float64, context []byte) {
	for _, strategy := range e.Strategies {
		if strategy != nil {
			strategy.ApplyBias(logits, context)
		}
	}
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------
// Rationale: Stacking KGW (statistical) with Semantic (content-based) watermarks
// provides coverage against both statistical noise and paraphrase attacks.
