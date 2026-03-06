/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        detector/sliding_window.go
 * DESCRIPTION: Real-time sliding-window statistical analysis for text streams.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package detector

import (
	"llm-redteam-lab/backend/pkg/watermarking/core"
)

// ---------------------------------------------------------------------------------
// SLIDING WINDOW ENGINE
// ---------------------------------------------------------------------------------

// SlidingWindowResult holds detection metrics for a specific window of text.
type SlidingWindowResult struct {
	StartIndex int
	EndIndex   int
	Result     core.DetectionResult
}

// SlidingWindowDetector wraps a standard detector to provide temporal analysis.
type SlidingWindowDetector struct {
	BaseDetector core.Detector
	WindowSize   int
	Stride       int
}

// NewSlidingWindowDetector initializes a windowed analysis engine.
func NewSlidingWindowDetector(base core.Detector, size int, stride int) *SlidingWindowDetector {
	return &SlidingWindowDetector{
		BaseDetector: base,
		WindowSize:   size,
		Stride:       stride,
	}
}

// AnalyzeStream performs sliding window detection over a long token sequence.
// Returns a slice of results, where each result corresponds to a specific segment.
func (d *SlidingWindowDetector) AnalyzeStream(tokens []int, contextSeed []byte) []SlidingWindowResult {
	var detailedResults []SlidingWindowResult
	if len(tokens) < d.WindowSize {
		// If total length is smaller than window, perform single detection
		res := d.BaseDetector.Detect(tokens, contextSeed)
		detailedResults = append(detailedResults, SlidingWindowResult{
			StartIndex: 0,
			EndIndex:   len(tokens),
			Result:     res,
		})
		return detailedResults
	}

	for i := 0; i <= len(tokens)-d.WindowSize; i += d.Stride {
		end := i + d.WindowSize
		windowTokens := tokens[i:end]

		// Note: Accurate context reconstruction for internal windows requires
		// the token preceding the window.
		var windowSeed []byte
		if i == 0 {
			windowSeed = contextSeed
		} else {
			windowSeed = []byte{byte(tokens[i-1])}
		}

		res := d.BaseDetector.Detect(windowTokens, windowSeed)
		detailedResults = append(detailedResults, SlidingWindowResult{
			StartIndex: i,
			EndIndex:   end,
			Result:     res,
		})
	}

	return detailedResults
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------
// Rationale: Sliding windows prevent dilution of the watermark signal in mixed
// (AI + Human) content streams.
