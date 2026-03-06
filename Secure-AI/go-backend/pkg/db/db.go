package db

import (
	"database/sql"
	"fmt"
	"log"
	"os"

	_ "github.com/lib/pq"
)

var DB *sql.DB

func InitDB() {
	host := os.Getenv("DB_HOST")
	port := os.Getenv("DB_PORT")
	user := os.Getenv("DB_USER")
	password := os.Getenv("DB_PASSWORD")
	dbname := os.Getenv("DB_NAME")
	sslmode := os.Getenv("DB_SSLMODE")

	if host == "" {
		log.Println("Database host not set, skipping DB initialization")
		return
	}

	connStr := fmt.Sprintf("host=%s port=%s user=%s password=%s dbname=%s sslmode=%s connect_timeout=5",
		host, port, user, password, dbname, sslmode)

	var err error
	DB, err = sql.Open("postgres", connStr)
	if err != nil {
		log.Printf("[DB] Warning: Error opening database: %v — running without DB", err)
		return
	}

	err = DB.Ping()
	if err != nil {
		log.Printf("[DB] Warning: Cannot reach database at %s:%s — %v. Running without DB (auth features disabled).", host, port, err)
		DB = nil
		return
	}

	fmt.Println("Successfully connected to the database")
	createTable()
}

func createTable() {
	if DB == nil {
		log.Println("[DB] Skipping table creation — no active DB connection")
		return
	}
	query := `
	CREATE TABLE IF NOT EXISTS "secure-AI Users" (
		id SERIAL PRIMARY KEY,
		email TEXT UNIQUE NOT NULL,
		password TEXT NOT NULL,
		created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
	);`

	_, err := DB.Exec(query)
	if err != nil {
		log.Printf("[DB] Warning: Error creating users table: %v", err)
	}
}
