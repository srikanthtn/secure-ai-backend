/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/model.go
 * DESCRIPTION: Statistical Tri-gram Language Model for improved coherence.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.1.0
 * =================================================================================
 */

package watermark

import (
	"fmt"
	"strings"
)

// StatisticalModel implements core.Model using a Tri-gram transition matrix.
type StatisticalModel struct {
	// key: "token1:token2", value: map[token3]probability
	transitions map[string]map[int]float64
	vocabSize   int
	tokenizer   *SimpleTokenizer
}

// NewStatisticalModel trains a tri-gram model on a corpus.
func NewStatisticalModel(corpus string, tokenizer *SimpleTokenizer) *StatisticalModel {
	m := &StatisticalModel{
		transitions: make(map[string]map[int]float64),
		vocabSize:   tokenizer.VocabSize(),
		tokenizer:   tokenizer,
	}

	words := strings.Fields(strings.ToLower(corpus))
	ids := make([]int, 0)
	for _, w := range words {
		w = strings.Trim(w, ".,!?;:()\"")
		if id := tokenizer.GetID(w); id != -1 {
			ids = append(ids, id)
		}
	}

	// Build Tri-gram transitions ( (token1, token2) -> token3 )
	for i := 0; i < len(ids)-2; i++ {
		t1 := ids[i]
		t2 := ids[i+1]
		t3 := ids[i+2]

		key := fmt.Sprintf("%d:%d", t1, t2)
		if _, ok := m.transitions[key]; !ok {
			m.transitions[key] = make(map[int]float64)
		}
		m.transitions[key][t3]++
	}

	// Normalize probabilities
	for key := range m.transitions {
		total := 0.0
		for next := range m.transitions[key] {
			total += m.transitions[key][next]
		}
		for next := range m.transitions[key] {
			m.transitions[key][next] /= total
		}
	}

	return m
}

// GetLogits returns normalized log-probabilities for the next token given context.
func (m *StatisticalModel) GetLogits(context []byte) []float64 {
	logits := make([]float64, m.vocabSize)

	// Default to uniform distribution (low logits)
	for i := range logits {
		logits[i] = -5.0
	}

	// Try to use the last TWO tokens for tri-gram transition
	if len(context) >= 2 {
		t1 := int(context[len(context)-2])
		t2 := int(context[len(context)-1])
		key := fmt.Sprintf("%d:%d", t1, t2)

		if trans, ok := m.transitions[key]; ok {
			for nextID, prob := range trans {
				if prob > 0 {
					logits[nextID] = 12.0 * prob // Stronger boost for N-gram consistency
				}
			}
			return logits
		}
	}

	// Fallback to Bi-gram logic if tri-gram context is missing
	if len(context) >= 1 {
		lastTokenID := int(context[len(context)-1])
		// Optimization: search for any key starting with "lastTokenID:"
		for key, trans := range m.transitions {
			if strings.HasPrefix(key, fmt.Sprintf("%d:", lastTokenID)) {
				for nextID, prob := range trans {
					if prob > 0 && logits[nextID] < 0 { // Don't overwrite tri-gram
						logits[nextID] = 8.0 * prob
					}
				}
			}
		}
	}

	return logits
}
