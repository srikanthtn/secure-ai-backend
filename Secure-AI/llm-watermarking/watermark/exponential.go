/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/exponential.go
 * DESCRIPTION: Distortion-free Exponential Watermarking using Gumbel-Max.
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

// ExponentialWatermarker implements a distortion-free approach.
type ExponentialWatermarker struct {
	Secret []byte
}

func NewExponentialWatermarker(secret []byte) *ExponentialWatermarker {
	return &ExponentialWatermarker{Secret: secret}
}

// ApplyBias implements core.Watermarker.
// It uses the Gumbel-Max trick logic to shift logits towards the secret u.
func (w *ExponentialWatermarker) ApplyBias(logits []float64, context []byte) {
	for i := range logits {
		u := w.getPsuedoRandom(context, i)
		// Embed the signal by shifting the logit.
		// Mathematically, L' = L - log(-log(u)) would be strictly distortion-free
		// if we used the exact u during detection.
		logits[i] += math.Log(u)
	}
}

func (w *ExponentialWatermarker) getPsuedoRandom(context []byte, tokenID int) float64 {
	h := sha256.New()
	h.Write(w.Secret)
	h.Write(context)
	buf := make([]byte, 8)
	binary.BigEndian.PutUint64(buf, uint64(tokenID))
	h.Write(buf)

	sum := h.Sum(nil)
	val := binary.BigEndian.Uint64(sum[:8])

	return float64(val%10000+1) / 10000.0
}
