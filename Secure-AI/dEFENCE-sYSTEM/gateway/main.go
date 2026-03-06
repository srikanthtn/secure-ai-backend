package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/gorilla/mux"
	"github.com/joho/godotenv"
	"github.com/user/defence-engine-gateway/middleware"
	"github.com/user/defence-engine-gateway/proxy"
)

func main() {
	// Load environment variables
	if err := godotenv.Load("../.env"); err != nil {
		log.Printf("Warning: .env file not found: %v", err)
	}

	port := os.Getenv("GATEWAY_PORT")
	if port == "" {
		port = "8090"
	}

	r := mux.NewRouter()

	// Public Health Check
	r.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"healthy","service":"DEFENENCE-ENGINE-GATEWAY"}`))
	}).Methods("GET")

	// Protected Secure Prompt API
	secureAPI := r.PathPrefix("/api/v1").Subrouter()
	secureAPI.Use(middleware.Logging)
	secureAPI.Use(middleware.JWTMiddleware)
	secureAPI.Use(middleware.RateLimit)
	secureAPI.Use(middleware.InjectionFilter)

	// Forward to Python Security Service
	secureAPI.HandleFunc("/prompt", proxy.ForwardToSecurityService).Methods("POST")

	srv := &http.Server{
		Addr:         ":" + port,
		Handler:      r,
		ReadTimeout:  300 * time.Second,
		WriteTimeout: 300 * time.Second,
		IdleTimeout:  600 * time.Second,
	}

	// Graceful shutdown
	go func() {
		log.Printf("DEFENENCE-ENGINE Gateway starting on port %s", port)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("Listen: %s\n", err)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	<-stop

	log.Println("Shutting down gateway...")
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := srv.Shutdown(ctx); err != nil {
		log.Fatalf("Server forced to shutdown: %v", err)
	}

	log.Println("Gateway exiting gracefully")
}
