/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/kgw.go
 * DESCRIPTION: Implementation of the Kirchenbauer et al. (KGW) watermarking strategy.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.0.1
 * =================================================================================
 */

package watermark

import (
	"crypto/sha256"
	"encoding/binary"
)

// ---------------------------------------------------------------------------------
// KGW STRATEGY IMPLEMENTATION
// ---------------------------------------------------------------------------------

// KGWWatermarker implements core.Watermarker using the Kirchenbauer strategy.
// It partitions the vocabulary into green and red lists based on previous tokens.
type KGWWatermarker struct {
	Secret     []byte  // Private key for partitioning
	GreenRatio float64 // Percentage of vocabulary to mark as 'green' (typically 0.5)
	Bias       float64 // Delta added to green token logits (typically 1.0 - 5.0)
}

// NewKGWWatermarker creates a new instance of the KGW watermarking strategy.
// Parameters:
//
//	secret - The owner's secret key for detection.
//	ratio  - Fraction of bits intended to be on the green list.
//	bias   - The magnitude of the shift applied to logits.
func NewKGWWatermarker(secret []byte, ratio float64, bias float64) *KGWWatermarker {
	return &KGWWatermarker{
		Secret:     secret,
		GreenRatio: ratio,
		Bias:       bias,
	}
}

// ApplyBias shifts the distribution of tokens towards the green list.
// This is the core embedding operation at sampling time.
func (k *KGWWatermarker) ApplyBias(logits []float64, context []byte) {
	for i := range logits {
		if k.isGreenToken(context, i) {
			logits[i] += k.Bias
		}
	}
}

// ---------------------------------------------------------------------------------
// PRIVATE UTILITIES
// ---------------------------------------------------------------------------------

// isGreenToken deterministically determines if a token belongs to the green list.
// Navigation: This uses SHA-256 to ensure the lists are cryptographically unpredictable.
func (k *KGWWatermarker) isGreenToken(context []byte, tokenID int) bool {
	h := sha256.New()
	h.Write(k.Secret)
	h.Write(context)

	buf := make([]byte, 8)
	binary.BigEndian.PutUint64(buf, uint64(tokenID))
	h.Write(buf)

	hash := h.Sum(nil)
	val := binary.BigEndian.Uint64(hash[:8])

	threshold := uint64(float64(^uint64(0)) * k.GreenRatio)
	return val < threshold
}

// ---------------------------------------------------------------------------------
// FOOTER
// ---------------------------------------------------------------------------------

