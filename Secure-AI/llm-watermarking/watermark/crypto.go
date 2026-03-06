/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        crypto.go
 * DESCRIPTION: Cryptographic utility for unified modality-specific key derivation.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package watermark

import (
	"crypto/hmac"
	"crypto/sha256"
)

// DeriveSubKey generates a modality-specific sub-key from a master secret.
// This ensures that a single ownership signal identifies the model across Text, Image, and Video.
func DeriveSubKey(masterKey []byte, modality string) []byte {
	h := hmac.New(sha256.New, masterKey)
	h.Write([]byte(modality))
	return h.Sum(nil)
}

// UnifiedKeyset holds derived keys for all supported modalities.
type UnifiedKeyset struct {
	Master []byte
	Text   []byte
	Image  []byte
	Video  []byte
}

// NewUnifiedKeyset initializes modality keys from a single master secret.
func NewUnifiedKeyset(master []byte) *UnifiedKeyset {
	return &UnifiedKeyset{
		Master: master,
		Text:   DeriveSubKey(master, "text-kgw"),
		Image:  DeriveSubKey(master, "image-dct"),
		Video:  DeriveSubKey(master, "video-tsp"),
	}
}
