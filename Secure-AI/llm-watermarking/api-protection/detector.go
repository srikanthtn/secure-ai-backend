/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        api-protection/detector.go
 * DESCRIPTION: Detection engine for API-level watermarking with batch support.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package apiprotection

import (
	"errors"
	"fmt"
	"math"
	"time"
)

// DetectionResult contains watermark detection results
type DetectionResult struct {
	IsWatermarked bool
	Confidence    float64
	ZScore        float64
	PValue        float64
	GreenRatio    float64
	ExpectedRatio float64
	TokenCount    int
	ClientID      string
	DetectionTime time.Time
}

// DetectionEngine analyzes models for watermark presence
type DetectionEngine struct {
	config    *Config
	vocabSize int
}

// NewDetectionEngine creates a new detection engine
func NewDetectionEngine(config *Config, vocabSize int) *DetectionEngine {
	return &DetectionEngine{
		config:    config,
		vocabSize: vocabSize,
	}
}

// Detect analyzes token sequence for watermark
func (de *DetectionEngine) Detect(
	tokens []int,
	clientID string,
) (*DetectionResult, error) {
	if len(tokens) < de.config.MinDetectLength {
		return nil, fmt.Errorf("insufficient tokens: %d < %d",
			len(tokens), de.config.MinDetectLength)
	}

	// Create temporary watermarker for detection
	aw, err := NewAPIWatermarker(de.config, de.vocabSize)
	if err != nil {
		return nil, err
	}

	greenCount := 0
	totalCount := 0

	// Analyze token pairs
	for i := 0; i < len(tokens)-1; i++ {
		prevToken := tokens[i]
		currentToken := tokens[i+1]

		greenList := aw.GenerateGreenList(prevToken, clientID)

		if greenList[currentToken] {
			greenCount++
		}
		totalCount++
	}

	if totalCount == 0 {
		return &DetectionResult{
			IsWatermarked: false,
			Confidence:    0,
		}, nil
	}

	// Calculate statistics
	greenRatio := float64(greenCount) / float64(totalCount)
	expectedRatio := de.config.Gamma
	variance := expectedRatio * (1 - expectedRatio) / float64(totalCount)

	if variance == 0 {
		variance = 1e-10 // Avoid division by zero
	}

	// Compute z-score
	zScore := (greenRatio - expectedRatio) / math.Sqrt(variance)

	// Calculate p-value (two-tailed test)
	pValue := 2 * (1 - normalCDF(math.Abs(zScore)))

	// Determine confidence
	confidence := math.Min(math.Abs(zScore)/4.0, 1.0)
	isWatermarked := zScore > de.config.ZScoreThreshold

	return &DetectionResult{
		IsWatermarked: isWatermarked,
		Confidence:    confidence,
		ZScore:        zScore,
		PValue:        pValue,
		GreenRatio:    greenRatio,
		ExpectedRatio: expectedRatio,
		TokenCount:    totalCount,
		ClientID:      clientID,
		DetectionTime: time.Now(),
	}, nil
}

// normalCDF computes the standard normal cumulative distribution
func normalCDF(x float64) float64 {
	return 0.5 * (1 + math.Erf(x/math.Sqrt2))
}

// BatchDetect performs detection on multiple samples
func (de *DetectionEngine) BatchDetect(
	samples [][]int,
	clientID string,
) (*DetectionResult, error) {
	if len(samples) == 0 {
		return nil, errors.New("no samples provided")
	}

	var totalGreenCount, totalTokenCount int
	var sumZScore float64

	for _, tokens := range samples {
		result, err := de.Detect(tokens, clientID)
		if err != nil {
			continue // Skip invalid samples
		}

		totalGreenCount += int(result.GreenRatio * float64(result.TokenCount))
		totalTokenCount += result.TokenCount
		sumZScore += result.ZScore
	}

	if totalTokenCount == 0 {
		return nil, errors.New("no valid samples for detection")
	}

	// Aggregate statistics
	avgGreenRatio := float64(totalGreenCount) / float64(totalTokenCount)

	// Recompute aggregate z-score
	expectedRatio := de.config.Gamma
	variance := expectedRatio * (1 - expectedRatio) / float64(totalTokenCount)
	aggregateZScore := (avgGreenRatio - expectedRatio) / math.Sqrt(variance)

	confidence := math.Min(math.Abs(aggregateZScore)/4.0, 1.0)
	isWatermarked := aggregateZScore > de.config.ZScoreThreshold

	return &DetectionResult{
		IsWatermarked: isWatermarked,
		Confidence:    confidence,
		ZScore:        aggregateZScore,
		GreenRatio:    avgGreenRatio,
		ExpectedRatio: expectedRatio,
		TokenCount:    totalTokenCount,
		ClientID:      clientID,
		DetectionTime: time.Now(),
	}, nil
}
