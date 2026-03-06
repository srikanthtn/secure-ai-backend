package main

import (
	"log"

	"github.com/gofiber/fiber/v2"
	"github.com/gofiber/fiber/v2/middleware/cors"
	"github.com/gofiber/fiber/v2/middleware/logger"

	"llm-watermarking/server/handlers"
)

func main() {
	app := fiber.New(fiber.Config{
		AppName: "Aristotle Lumen Enterprise API v1.0",
	})

	// Middleware
	app.Use(logger.New())
	app.Use(cors.New(cors.Config{
		AllowOrigins: "*",
		AllowHeaders: "Origin, Content-Type, Accept",
	}))

	// Root welcome
	app.Get("/", func(c *fiber.Ctx) error {
		return c.JSON(fiber.Map{
			"product":   "Aristotle Lumen Enterprise API",
			"version":   "1.0.0",
			"status":    "Online",
			"endpoints": []string{"/api/v1/watermark", "/api/v1/security", "/api/v1/image", "/health"},
		})
	})

	// API Routes
	api := app.Group("/api/v1")

	// Watermarking Routes
	watermark := api.Group("/watermark")
	watermark.Post("/generate", handlers.HandleGenerate)
	watermark.Post("/detect", handlers.HandleDetect)

	// Forensic &	// Security & Red-Teaming
	security := api.Group("/security")
	security.Get("/fingerprint", handlers.HandleFingerprint)
	security.Get("/audit", handlers.HandleAudit)
	security.Post("/probe-theft", handlers.HandleTheftProbe)

	// Image Forensic Routes
	image := api.Group("/image")
	image.Post("/embed", handlers.HandleImageEmbed)
	image.Post("/detect", handlers.HandleImageDetect)

	// Health check
	app.Get("/health", func(c *fiber.Ctx) error {
		return c.SendString("Aristotle Lumen API is Online 🛡️")
	})

	log.Fatal(app.Listen(":8084"))

}
