/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        api-protection/config.go
 * DESCRIPTION: Configuration and validation for API-level watermarking.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package apiprotection

import (
	"errors"
	"time"
)

// Config holds watermarking configuration
type Config struct {
	// Secret key for watermark generation - keep secure!
	SecretKey []byte

	// Watermark embedding rate (0.0 - 1.0)
	// Lower values = less frequent watermarks = stealthier
	EmbedRate float64

	// Green list ratio - fraction of vocabulary in green list
	Gamma float64

	// Logit boost for green list tokens
	Delta float64

	// Minimum text length for watermark detection
	MinDetectLength int

	// Z-score threshold for detection confidence
	ZScoreThreshold float64

	// Client-specific watermarking enabled
	ClientSpecific bool

	// Time-based watermark rotation interval
	RotationInterval time.Duration
}

// DefaultConfig returns recommended configuration
func DefaultConfig() *Config {
	return &Config{
		SecretKey:        nil, // Must be provided
		EmbedRate:        0.3, // 30% of responses watermarked
		Gamma:            0.5, // 50% green list
		Delta:            2.0, // Logit boost
		MinDetectLength:  50,  // Minimum 50 tokens
		ZScoreThreshold:  2.0, // 95% confidence
		ClientSpecific:   true,
		RotationInterval: 24 * time.Hour,
	}
}

// Validate checks configuration validity
func (c *Config) Validate() error {
	if len(c.SecretKey) == 0 {
		return errors.New("secret key required")
	}
	if c.EmbedRate < 0 || c.EmbedRate > 1 {
		return errors.New("embed rate must be between 0 and 1")
	}
	if c.Gamma <= 0 || c.Gamma >= 1 {
		return errors.New("gamma must be between 0 and 1")
	}
	return nil
}
