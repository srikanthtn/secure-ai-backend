/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        redteam/attacks.go
 * DESCRIPTION: Adversarial attack simulations for watermark robustness testing.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.2.0
 * =================================================================================
 */

package redteam

import (
	"math/rand"
	"time"
)

// ---------------------------------------------------------------------------------
// ATTACK SUITE
// ---------------------------------------------------------------------------------

// SimulationResult captures the state of tokens before and after an attack.
type SimulationResult struct {
	OriginalTokens []int
	AttackedTokens []int
	AttackType     string
}

// TokenNoiseAttack simulates character-level or token-level replacement (e.g., typos, synonym swaps).
func TokenNoiseAttack(tokens []int, noiseLevel float64, vocabSize int) []int {
	rand.Seed(time.Now().UnixNano())
	attacked := make([]int, len(tokens))
	copy(attacked, tokens)

	for i := range attacked {
		if rand.Float64() < noiseLevel {
			attacked[i] = rand.Intn(vocabSize)
		}
	}
	return attacked
}

// TruncationAttack simulates early termination of the generated text.
func TruncationAttack(tokens []int, keepRatio float64) []int {
	length := int(float64(len(tokens)) * keepRatio)
	if length < 1 {
		length = 1
	}
	return tokens[:length]
}

// SentenceReorderingAttack simulates swapping chunks of text.
func SentenceReorderingAttack(tokens []int) []int {
	if len(tokens) < 4 {
		return tokens
	}
	rand.Seed(time.Now().UnixNano())
	attacked := make([]int, len(tokens))
	copy(attacked, tokens)

	mid := len(tokens) / 2
	// Split into two halves and swap
	firstHalf := attacked[:mid]
	secondHalf := attacked[mid:]

	final := append(secondHalf, firstHalf...)
	return final
}

// LLMParaphraseAttack simulates an LLM rewriting the text.
func LLMParaphraseAttack(tokens []int, intensity float64, vocabSize int) []int {
	rand.Seed(time.Now().UnixNano())
	attacked := make([]int, len(tokens))
	copy(attacked, tokens)

	for i := range attacked {
		if rand.Float64() < intensity {
			attacked[i] = rand.Intn(vocabSize)
		}
	}

	for i := 0; i < len(attacked)-1; i += 2 {
		if rand.Float64() < intensity/2 {
			attacked[i], attacked[i+1] = attacked[i+1], attacked[i]
		}
	}

	return attacked
}

// BackTranslationAttack simulates translating text to another language and back.
// This typically introduces synonym swaps and minor grammatical reordering.
func BackTranslationAttack(tokens []int, intensity float64, vocabSize int) []int {
	// Simulated by token substitution (20% lower than paraphrase) and minor reordering
	return LLMParaphraseAttack(tokens, intensity*0.8, vocabSize)
}

// HumanRewritingAttack simulates a human modifying the text.
// This is typically the most destructive attack as it changes style, structure, and vocabulary.
func HumanRewritingAttack(tokens []int, intensity float64, vocabSize int) []int {
	// Simulated by high token substitution and aggressive reordering
	rand.Seed(time.Now().UnixNano())
	attacked := LLMParaphraseAttack(tokens, intensity*1.5, vocabSize)

	// Add more structural shuffling
	if len(attacked) > 5 {
		for i := 0; i < 3; i++ {
			a := rand.Intn(len(attacked))
			b := rand.Intn(len(attacked))
			attacked[a], attacked[b] = attacked[b], attacked[a]
		}
	}
	return attacked
}

// HighTempResamplingAttack (Simulation)
func HighTempResamplingAttack(tokens []int, tempShift float64, vocabSize int) []int {
	return TokenNoiseAttack(tokens, tempShift*0.2, vocabSize)
}
