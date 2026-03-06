/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/kgw_hardened.go
 * DESCRIPTION: Hardened and Adaptive KGW watermarking strategies.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package watermark

import (
	"crypto/sha256"
	"encoding/binary"
	"math"
)

// ---------------------------------------------------------------------------------
// HARDENED WATERMARKER
// ---------------------------------------------------------------------------------

// AdaptiveKGWWatermarker implements core.Watermarker with entropy-aware biasing.
// Strategy: Higher bias is applied to tokens where the model is uncertain (high entropy).
type AdaptiveKGWWatermarker struct {
	Secret        []byte
	GreenRatio    float64
	BaseBias      float64
	EntropyWeight float64
}

func NewAdaptiveKGWWatermarker(secret []byte, ratio float64, bias float64) *AdaptiveKGWWatermarker {
	return &AdaptiveKGWWatermarker{
		Secret:        secret,
		GreenRatio:    ratio,
		BaseBias:      bias,
		EntropyWeight: 2.0, // Multiplier for high-entropy regions
	}
}

// ApplyBias shifts the distribution using an adaptive delta.
func (k *AdaptiveKGWWatermarker) ApplyBias(logits []float64, context []byte) {
	entropy := k.calculateEntropy(logits)

	// Adaptive Bias: Delta = BaseBias * (1 + weight * entropy)
	// High entropy -> larger delta allowed without visible quality loss.
	adaptiveBias := k.BaseBias * (1.0 + k.EntropyWeight*entropy)

	for i := range logits {
		if k.isGreenToken(context, i) {
			logits[i] += adaptiveBias
		}
	}
}

// ---------------------------------------------------------------------------------
// PRIVATE UTILITIES
// ---------------------------------------------------------------------------------

func (k *AdaptiveKGWWatermarker) calculateEntropy(logits []float64) float64 {
	// Simplified Softmax + Entropy
	maxLogit := -math.MaxFloat64
	for _, l := range logits {
		if l > maxLogit {
			maxLogit = l
		}
	}

	sumExp := 0.0
	for _, l := range logits {
		sumExp += math.Exp(l - maxLogit)
	}

	entropy := 0.0
	for _, l := range logits {
		p := math.Exp(l-maxLogit) / sumExp
		if p > 0 {
			entropy -= p * math.Log2(p)
		}
	}

	// Normalize entropy by vocab size for scaling
	return entropy / math.Log2(float64(len(logits)))
}

func (k *AdaptiveKGWWatermarker) isGreenToken(context []byte, tokenID int) bool {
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
// Security Improvement: Adaptive biasing complicates 'Entropy Attacks' by
// varying the signal strength based on the underlying text complexity.
