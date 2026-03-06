/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        api-protection/watermarker.go
 * DESCRIPTION: Dynamic API protection watermarker with client-specific rotation.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package apiprotection

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/binary"
	"fmt"
	"math/rand"
	"sync"
	"time"
)

// APIWatermarker provides dynamic watermarking for LLM APIs
type APIWatermarker struct {
	config    *Config
	vocabSize int

	// Time-based key rotation
	keyMutex   sync.RWMutex
	currentKey []byte
	keyTime    time.Time

	// Client tracking for specific watermarking
	clientMu   sync.RWMutex
	clientKeys map[string][]byte
}

// NewAPIWatermarker creates a new API watermarker
func NewAPIWatermarker(config *Config, vocabSize int) (*APIWatermarker, error) {
	if err := config.Validate(); err != nil {
		return nil, fmt.Errorf("invalid config: %w", err)
	}

	aw := &APIWatermarker{
		config:     config,
		vocabSize:  vocabSize,
		currentKey: config.SecretKey,
		keyTime:    time.Now(),
		clientKeys: make(map[string][]byte),
	}

	return aw, nil
}

// ShouldWatermark determines if a response should be watermarked
func (aw *APIWatermarker) ShouldWatermark(clientID string, queryHash uint64) bool {
	// Check embed rate first
	if aw.config.EmbedRate <= 0 {
		return false
	}

	// Create deterministic decision based on client and query
	h := hmac.New(sha256.New, aw.config.SecretKey)
	h.Write([]byte(clientID))
	binary.Write(h, binary.BigEndian, queryHash)
	hash := h.Sum(nil)

	// Use hash to determine if this query should be watermarked
	value := binary.BigEndian.Uint64(hash[:8])
	probability := float64(value) / float64(^uint64(0))

	return probability < aw.config.EmbedRate
}

// GenerateGreenList creates green list for given context
func (aw *APIWatermarker) GenerateGreenList(
	prevToken int,
	clientID string,
) []bool {
	aw.keyMutex.RLock()
	key := aw.currentKey
	aw.keyMutex.RUnlock()

	// Use client-specific key if enabled
	if aw.config.ClientSpecific && clientID != "" {
		key = aw.getClientKey(clientID)
	}

	greenList := make([]bool, aw.vocabSize)

	// Create deterministic hash from key and previous token
	h := hmac.New(sha256.New, key)
	binary.Write(h, binary.BigEndian, int64(prevToken))
	hash := h.Sum(nil)

	// Use hash to seed RNG for reproducible green list
	seed := int64(binary.BigEndian.Uint64(hash[:8]))
	rng := rand.New(rand.NewSource(seed))

	// Select green list tokens
	greenCount := int(float64(aw.vocabSize) * aw.config.Gamma)
	selected := make(map[int]bool)

	for len(selected) < greenCount {
		idx := rng.Intn(aw.vocabSize)
		if !selected[idx] {
			selected[idx] = true
			greenList[idx] = true
		}
	}

	return greenList
}

// getClientKey returns or creates client-specific key
func (aw *APIWatermarker) getClientKey(clientID string) []byte {
	aw.clientMu.RLock()
	key, exists := aw.clientKeys[clientID]
	aw.clientMu.RUnlock()

	if exists {
		return key
	}

	// Generate new client-specific key
	aw.clientMu.Lock()
	defer aw.clientMu.Unlock()

	// Check again in case another goroutine created it
	if key, exists = aw.clientKeys[clientID]; exists {
		return key
	}

	h := hmac.New(sha256.New, aw.config.SecretKey)
	h.Write([]byte(clientID))
	key = h.Sum(nil)
	aw.clientKeys[clientID] = key

	return key
}
