/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        watermark/tokenizer.go
 * DESCRIPTION: Simple dictionary-based tokenizer for mapping text to IDs.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * VERSION:     1.0.0
 * =================================================================================
 */

package watermark

import (
	"strings"
)

// SimpleTokenizer maps words to IDs and vice versa.
type SimpleTokenizer struct {
	wordToId map[string]int
	idToWord map[int]string
	vocab    []string
}

// NewSimpleTokenizer builds a vocabulary from a string corpus.
func NewSimpleTokenizer(corpus string) *SimpleTokenizer {
	t := &SimpleTokenizer{
		wordToId: make(map[string]int),
		idToWord: make(map[int]string),
	}

	words := strings.Fields(strings.ToLower(corpus))
	uniqueWords := make(map[string]bool)
	for _, w := range words {
		// Clean word punctuation
		w = strings.Trim(w, ".,!?;:()\"")
		if w != "" && !uniqueWords[w] {
			id := len(t.vocab)
			t.wordToId[w] = id
			t.idToWord[id] = w
			t.vocab = append(t.vocab, w)
			uniqueWords[w] = true
		}
	}
	return t
}

func (t *SimpleTokenizer) VocabSize() int {
	return len(t.vocab)
}

func (t *SimpleTokenizer) Encode(text string) []int {
	words := strings.Fields(strings.ToLower(text))
	ids := make([]int, 0)
	for _, w := range words {
		w = strings.Trim(w, ".,!?;:()\"")
		if id, ok := t.wordToId[w]; ok {
			ids = append(ids, id)
		}
	}
	return ids
}

func (t *SimpleTokenizer) Decode(ids []int) string {
	words := make([]string, len(ids))
	for i, id := range ids {
		if w, ok := t.idToWord[id]; ok {
			words[i] = w
		} else {
			words[i] = "[UNK]"
		}
	}
	return strings.Join(words, " ")
}

func (t *SimpleTokenizer) GetWord(id int) string {
	return t.idToWord[id]
}

func (t *SimpleTokenizer) GetID(word string) int {
	return t.wordToId[word]
}
