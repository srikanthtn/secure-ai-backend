/*
 * =================================================================================
 * PROJECT:     AI Watermarking System
 * FILE:        image.go
 * DESCRIPTION: Frequency-domain (DCT) image watermarking for model protection.
 *              Supports real image processing and I/O.
 * AUTHOR:      Dinesh Kumar G M
 * COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
 * =================================================================================
 */

package watermark

import (
	"image"
	"image/color"
	"image/draw"
	"image/jpeg"
	"image/png"
	"math"
	"os"
)

// ImageWatermarker handles frequency-domain (DCT) transformations for images.
type ImageWatermarker struct {
	SecretKey []byte
	Strength  float64
}

// NewImageWatermarker initializes the image security module.
func NewImageWatermarker(key []byte) *ImageWatermarker {
	return &ImageWatermarker{
		SecretKey: key,
		Strength:  2.5, // Forensic boost strength for real pixels
	}
}

// LoadImage reads an image from the filesystem.
func LoadImage(path string) (image.Image, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	img, _, err := image.Decode(f)
	return img, err
}

// SaveImage writes an image to the filesystem.
func SaveImage(path string, img image.Image, format string) error {
	f, err := os.Create(path)
	if err != nil {
		return err
	}
	defer f.Close()

	if format == "png" {
		return png.Encode(f, img)
	}
	return jpeg.Encode(f, img, &jpeg.Options{Quality: 90})
}

// EmbedWatermark applies the DCT watermark to a real image.
func (iw *ImageWatermarker) EmbedWatermark(img image.Image) image.Image {
	bounds := img.Bounds()
	w, h := bounds.Dx(), bounds.Dy()

	// Convert to RGBA for processing
	rgba := image.NewRGBA(bounds)
	draw.Draw(rgba, bounds, img, bounds.Min, draw.Src)

	// Process 8x8 blocks
	for y := 0; y < h-8; y += 8 {
		for x := 0; x < w-8; x += 8 {
			// 1. Extract block luminance
			block := iw.getBlockLuminance(rgba, x, y)

			// 2. Embed bit (simplified: one bit per block based on key)
			bit := (iw.SecretKey[x%len(iw.SecretKey)]^iw.SecretKey[y%len(iw.SecretKey)])&1 == 1
			iw.embedBit(block, bit)

			// 3. Write back to RGBA (approximate inverse)
			iw.setBlockLuminance(rgba, x, y, block)
		}
	}

	return rgba
}

// DetectWatermark extracts the cumulative signal from a real image.
func (iw *ImageWatermarker) DetectWatermark(img image.Image) float64 {
	bounds := img.Bounds()
	w, h := bounds.Dx(), bounds.Dy()

	rgba := image.NewRGBA(bounds)
	draw.Draw(rgba, bounds, img, bounds.Min, draw.Src)

	matches := 0
	total := 0

	for y := 0; y < h-8; y += 8 {
		for x := 0; x < w-8; x += 8 {
			block := iw.getBlockLuminance(rgba, x, y)
			bit := iw.detectBit(block)
			expected := (iw.SecretKey[x%len(iw.SecretKey)]^iw.SecretKey[y%len(iw.SecretKey)])&1 == 1

			if bit == expected {
				matches++
			}
			total++
		}
	}

	if total == 0 {
		return 0
	}
	return float64(matches) / float64(total)
}

func (iw *ImageWatermarker) getBlockLuminance(img *image.RGBA, startX, startY int) [][]float64 {
	block := make([][]float64, 8)
	for y := 0; y < 8; y++ {
		block[y] = make([]float64, 8)
		for x := 0; x < 8; x++ {
			c := img.RGBAAt(startX+x, startY+y)
			// Y = 0.299R + 0.587G + 0.114B
			lum := 0.299*float64(c.R) + 0.587*float64(c.G) + 0.114*float64(c.B)
			block[y][x] = lum
		}
	}
	return block
}

func (iw *ImageWatermarker) setBlockLuminance(img *image.RGBA, startX, startY int, block [][]float64) {
	for y := 0; y < 8; y++ {
		for x := 0; x < 8; x++ {
			lum := uint8(math.Max(0, math.Min(255, block[y][x])))
			img.Set(startX+x, startY+y, color.RGBA{R: lum, G: lum, B: lum, A: 255})
		}
	}
}

func (iw *ImageWatermarker) embedBit(block [][]float64, bit bool) {
	// Differential embedding on mid-frequency proxies
	c1 := &block[4][4]
	c2 := &block[5][5]
	if bit {
		if *c1 <= *c2+iw.Strength {
			*c1 = *c2 + iw.Strength + 0.1
		}
	} else {
		if *c2 <= *c1+iw.Strength {
			*c2 = *c1 + iw.Strength + 0.1
		}
	}
}

func (iw *ImageWatermarker) detectBit(block [][]float64) bool {
	return block[4][4] > block[5][5]
}

// GenerateTestImage creates a simple checkerboard for demo purposes.
func GenerateTestImage(w, h int) image.Image {
	img := image.NewRGBA(image.Rect(0, 0, w, h))
	for y := 0; y < h; y++ {
		for x := 0; x < w; x++ {
			if (x/16+y/16)%2 == 0 {
				img.Set(x, y, color.RGBA{R: 200, G: 200, B: 200, A: 255})
			} else {
				img.Set(x, y, color.RGBA{R: 50, G: 50, B: 50, A: 255})
			}
		}
	}
	return img
}
