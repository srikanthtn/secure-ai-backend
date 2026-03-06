package models

import (
	"database/sql"
	"errors"
	"llm-redteam-lab/backend/pkg/db"

	"golang.org/x/crypto/bcrypt"
)

type User struct {
	ID       int    `json:"id"`
	Email    string `json:"email"`
	Password string `json:"-"`
}

func CreateUser(email, password string) error {
	if db.DB == nil {
		return errors.New("database unavailable — auth features disabled")
	}
	hashedPassword, err := bcrypt.GenerateFromPassword([]byte(password), bcrypt.DefaultCost)
	if err != nil {
		return err
	}

	query := `INSERT INTO "secure-AI Users" (email, password) VALUES ($1, $2)`
	_, err = db.DB.Exec(query, email, string(hashedPassword))
	return err
}

func AuthenticateUser(email, password string) (*User, error) {
	if db.DB == nil {
		return nil, errors.New("database unavailable — auth features disabled")
	}
	query := `SELECT id, email, password FROM "secure-AI Users" WHERE email = $1`
	var user User
	var hashedPassword string
	err := db.DB.QueryRow(query, email).Scan(&user.ID, &user.Email, &hashedPassword)
	if err != nil {
		if err == sql.ErrNoRows {
			return nil, errors.New("invalid email or password")
		}
		return nil, err
	}

	err = bcrypt.CompareHashAndPassword([]byte(hashedPassword), []byte(password))
	if err != nil {
		return nil, errors.New("invalid email or password")
	}

	return &user, nil
}
