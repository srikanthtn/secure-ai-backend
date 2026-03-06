/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/semantic.go
 * DESCRIPTION: Semantic Synonym Watermarker with context-triggered biasing.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.2.0
 * =================================================================================
 */

package watermark

import (
	"crypto/sha256"
	"encoding/binary"
)

// SemanticWatermarker embeds signals in synonym choice.
type SemanticWatermarker struct {
	Secret     []byte
	Synonyms   map[string][]string // Root word -> choice set
	ReverseMap map[int]string      // TokenID -> Root word it belongs to
	Tokenizer  *SimpleTokenizer
}

func NewSemanticWatermarker(secret []byte, tokenizer *SimpleTokenizer) *SemanticWatermarker {
	sw := &SemanticWatermarker{
		Secret:     secret,
		Tokenizer:  tokenizer,
		Synonyms:   make(map[string][]string),
		ReverseMap: make(map[int]string),
	}

	// Define semantic groups
	groups := map[string][]string{
		"artificial":  {"synthetic", "man-made", "simulated"},
		"behavior":    {"conduct", "actions", "manner"},
		"intelligent": {"smart", "clever", "advanced"},
		"create":      {"produce", "develop", "generate"},
		"aims":        {"intends", "purports", "strives"},
		"behavioral":  {"functional", "operational"},
	}

	for root, choices := range groups {
		sw.Synonyms[root] = choices
		// Map all members to the root group
		if id := tokenizer.GetID(root); id != -1 {
			sw.ReverseMap[id] = root
		}
		for _, c := range choices {
			if id := tokenizer.GetID(c); id != -1 {
				sw.ReverseMap[id] = root
			}
		}
	}

	return sw
}

// ApplyBias implements core.Watermarker.
// It only biases a synonym group if the model ALREADY chose a word from that group.
func (s *SemanticWatermarker) ApplyBias(logits []float64, context []byte) {
	// 1. Identify the concept the model naturally wants to use (Top-1)
	bestID := 0
	maxLogit := logits[0]
	for i, l := range logits {
		if l > maxLogit {
			maxLogit = l
			bestID = i
		}
	}

	// 2. Check if this ID belongs to a known semantic group
	root, exists := s.ReverseMap[bestID]
	if !exists {
		return // Not a semantic keyword, let the model decide normally
	}

	// 3. Trigger context-aware synonym selection for this specific group
	choices := s.Synonyms[root]

	h := sha256.New()
	h.Write(s.Secret)
	h.Write(context)
	h.Write([]byte(root)) // Anchor to the concept
	sum := h.Sum(nil)

	totalOptions := len(choices) + 1
	choiceIdx := int(binary.BigEndian.Uint64(sum[:8]) % uint64(totalOptions))

	var targetID int
	if choiceIdx == 0 {
		targetID = s.Tokenizer.GetID(root)
	} else {
		targetID = s.Tokenizer.GetID(choices[choiceIdx-1])
	}

	if targetID != -1 && targetID < len(logits) {
		// Suppress other options in the same group and boost the chosen one
		// This is "Selection Watermarking"
		groupIDs := []int{s.Tokenizer.GetID(root)}
		for _, c := range choices {
			groupIDs = append(groupIDs, s.Tokenizer.GetID(c))
		}

		for _, gid := range groupIDs {
			if gid != -1 && gid < len(logits) {
				logits[gid] = -10.0 // Suppress
			}
		}
		logits[targetID] = maxLogit + 5.0 // Boost to be the definitive winner
	}
}
