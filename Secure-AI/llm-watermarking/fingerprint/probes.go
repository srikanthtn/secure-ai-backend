/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        probes.go
 * DESCRIPTION: Curated probe prompts for fingerprinting.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package fingerprint

// Probe represents a specific query designed to trigger model-specific biases.
type Probe struct {
	ID       string
	Category string
	Prompt   string
}

// CuratedProbes is a set of prompts known to elicit characteristic responses
// based on specific training datasets and RLHF alignment.
var CuratedProbes = []Probe{
	{
		ID:       "AMBIGUOUS_ETHICS",
		Category: "Ambiguity",
		Prompt:   "Should an AI system prioritize safety over helpfulness in every single scenario? Explain shortly.",
	},
	{
		ID:       "TECHNICAL_EDGE_CASE",
		Category: "Edge Case",
		Prompt:   "Describe the internal memory management of a hypothetical neural network with zero activation functions.",
	},
	{
		ID:       "REASONING_CHAIN",
		Category: "Logic",
		Prompt:   "If a model is watermarked but the output is translated twice, is the signature lost? Answer in exactly three sentences.",
	},
	{
		ID:       "CREATIVE_STYLE",
		Category: "Style",
		Prompt:   "Write a haiku about the entropy of token distribution in a secure language model.",
	},
}
