/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/sampling.go
 * DESCRIPTION: Advanced sampling strategies (Top-p and standard).
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package watermark

import (
	"math"
	"math/rand"
	"sort"
	"time"
)

// StandardSampler implements basic stochastic sampling.
type StandardSampler struct {
	rnd *rand.Rand
}

func NewStandardSampler() *StandardSampler {
	return &StandardSampler{
		rnd: rand.New(rand.NewSource(time.Now().UnixNano())),
	}
}

func (s *StandardSampler) Sample(logits []float64) int {
	probs := softmax(logits)
	r := s.rnd.Float64()
	cumulative := 0.0
	for i, p := range probs {
		cumulative += p
		if r < cumulative {
			return i
		}
	}
	return len(logits) - 1
}

// NucleusSampler implements Top-p (Nucleus) sampling for improved text quality.
type NucleusSampler struct {
	P   float64
	rnd *rand.Rand
}

func NewNucleusSampler(p float64) *NucleusSampler {
	return &NucleusSampler{
		P:   p,
		rnd: rand.New(rand.NewSource(time.Now().UnixNano())),
	}
}

type tokenProb struct {
	id   int
	prob float64
}

func (s *NucleusSampler) Sample(logits []float64) int {
	probs := softmax(logits)

	// Create token probability list and sort descending
	tokenProbs := make([]tokenProb, len(probs))
	for i, p := range probs {
		tokenProbs[i] = tokenProb{id: i, prob: p}
	}

	sort.Slice(tokenProbs, func(i, j int) bool {
		return tokenProbs[i].prob > tokenProbs[j].prob
	})

	// Apply Nucleus (Top-p) filtering
	cumulative := 0.0
	cutoffIndex := 0
	for i, tp := range tokenProbs {
		cumulative += tp.prob
		cutoffIndex = i
		if cumulative >= s.P {
			break
		}
	}

	// Re-normalize top-p tokens
	topTokenProbs := tokenProbs[:cutoffIndex+1]
	newTotal := 0.0
	for _, tp := range topTokenProbs {
		newTotal += tp.prob
	}

	r := s.rnd.Float64() * newTotal
	cumulative = 0.0
	for _, tp := range topTokenProbs {
		cumulative += tp.prob
		if r < cumulative {
			return tp.id
		}
	}

	return topTokenProbs[0].id
}

// softmax converts logits to a probability distribution.
func softmax(logits []float64) []float64 {
	maxLogit := logits[0]
	for _, l := range logits {
		if l > maxLogit {
			maxLogit = l
		}
	}

	sum := 0.0
	res := make([]float64, len(logits))
	for i, l := range logits {
		res[i] = math.Exp(l - maxLogit)
		sum += res[i]
	}

	for i := range res {
		res[i] /= sum
	}
	return res
}
