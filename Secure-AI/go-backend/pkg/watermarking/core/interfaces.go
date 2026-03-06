/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        core/interfaces.go
 * DESCRIPTION: Core architectural abstractions for LLM watermarking engine.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package core

// ---------------------------------------------------------------------------------
// TYPE DEFINITIONS
// ---------------------------------------------------------------------------------

// AttributionDecision represents the final classification of a document.
type AttributionDecision string

const (
	DecisionWatermarked AttributionDecision = "WATERMARKED"
	DecisionSuspect     AttributionDecision = "SUSPECT"
	DecisionClean       AttributionDecision = "CLEAN"
)

// ---------------------------------------------------------------------------------
// INTERFACES
// ---------------------------------------------------------------------------------

// Watermarker defines the strategy for embedding watermarks into logits.
type Watermarker interface {
	ApplyBias(logits []float64, context []byte)
}

// Sampler defines the strategy for picking a token from a probability distribution.
type Sampler interface {
	Sample(logits []float64) int
}

// Model represents an LLM backend that provides raw logits for a given context.
type Model interface {
	GetLogits(context []byte) []float64
}

// Detector defines the strategy for identifying watermarks in token sequences.
type Detector interface {
	Detect(tokens []int, contextSeed []byte) DetectionResult
}

// ---------------------------------------------------------------------------------
// DATA MODELS
// ---------------------------------------------------------------------------------

// DetectionResult holds the outcome of a watermark detection operation.
type DetectionResult struct {
	ZScore       float64             // Standard deviations from the mean
	Confidence   float64             // Probability (0.0 - 1.0) of watermark presence
	Decision     AttributionDecision // Final classification
	GreenCount   int                 // Number of observed green tokens
	TotalTokens  int                 // Size of the analyzed sequence
	ExpectedMean float64             // Statistical expectation for green tokens
	TokenFlags   []bool              // Flags for each token: true = Green, false = Red
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------
// Documentation: https://github.com/dinesh-kumar-gm/ai-watermarking
