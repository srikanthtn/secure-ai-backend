/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        detector/detector.go
 * DESCRIPTION: Statistical detection engine for Identifying KGW watermarks.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package detector

import (
	"crypto/sha256"
	"encoding/binary"
	"math"

	"llm-redteam-lab/backend/pkg/watermarking/core"
)

// ---------------------------------------------------------------------------------
// DETECTION ENGINE
// ---------------------------------------------------------------------------------

// Thresholds for attribution logic
const (
	ThresholdWatermarked = 4.0 // Highly robust (p < 0.00003)
	ThresholdSuspect     = 2.0 // Needs further investigation (p < 0.023)
)

// KGWDetector implements the core.Detector interface for statistical analysis.
type KGWDetector struct {
	Secret     []byte
	GreenRatio float64
}

// NewKGWDetector initializes a detector instance with mandatory verification parameters.
func NewKGWDetector(secret []byte, ratio float64) *KGWDetector {
	return &KGWDetector{
		Secret:     secret,
		GreenRatio: ratio,
	}
}

// Detect analyzes a token sequence and returns a statistical breakdown of watermark evidence.
func (d *KGWDetector) Detect(tokens []int, contextSeed []byte) core.DetectionResult {
	if len(tokens) == 0 {
		return core.DetectionResult{Decision: core.DecisionClean}
	}

	greenCount := 0
	currentContext := contextSeed

	tokenFlags := make([]bool, len(tokens))
	// 1. Analyze the sequence and count green token hits
	for i, token := range tokens {
		isGreen := d.isGreenToken(currentContext, token)
		if isGreen {
			greenCount++
		}
		tokenFlags[i] = isGreen
		currentContext = []byte{byte(token)}
	}

	// 2. Statistical Metrics Calculation (Normal Approximation to Binomial)
	n := float64(len(tokens))
	expected := n * d.GreenRatio
	variance := n * d.GreenRatio * (1 - d.GreenRatio)
	stdDev := math.Sqrt(variance)

	z := 0.0
	if stdDev > 0 {
		z = (float64(greenCount) - expected) / stdDev
	}

	// 3. Attribution Decision Logic
	decision := core.DecisionClean
	if z >= ThresholdWatermarked {
		decision = core.DecisionWatermarked
	} else if z >= ThresholdSuspect {
		decision = core.DecisionSuspect
	}

	// 4. Result Synthesis
	return core.DetectionResult{
		ZScore:       z,
		Confidence:   0.5 * (1 + math.Erf(z/math.Sqrt(2))),
		Decision:     decision,
		GreenCount:   greenCount,
		TotalTokens:  len(tokens),
		ExpectedMean: expected,
		TokenFlags:   tokenFlags,
	}
}

// ---------------------------------------------------------------------------------
// PRIVATE UTILITIES
// ---------------------------------------------------------------------------------

// isGreenToken replicates the generation-time partitioning logic for verification.
func (d *KGWDetector) isGreenToken(context []byte, tokenID int) bool {
	h := sha256.New()
	h.Write(d.Secret)
	h.Write(context)

	buf := make([]byte, 8)
	binary.BigEndian.PutUint64(buf, uint64(tokenID))
	h.Write(buf)

	hash := h.Sum(nil)
	val := binary.BigEndian.Uint64(hash[:8])

	threshold := uint64(float64(^uint64(0)) * d.GreenRatio)
	return val < threshold
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------
// Statistical Thresholding Rationale:
// Z=2.0 -> Alpha=0.05 level of significance
// Z=4.0 -> Forensic level robustness
