package middleware

import (
	"net/http"
	"sync"
	"time"
)

type client struct {
	lastSeen time.Time
	count    int
}

var (
	clientsMap = make(map[string]*client)
	mu         sync.Mutex
)

func RateLimit(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()

		ip := r.RemoteAddr
		now := time.Now()

		if c, exists := clientsMap[ip]; exists {
			if now.Sub(c.lastSeen) > time.Minute {
				c.count = 0
			}
			c.lastSeen = now
			c.count++

			if c.count > 60 { // RPM Limit (60)
				http.Error(w, `{"error":"Rate limit exceeded"}`, http.StatusTooManyRequests)
				return
			}
		} else {
			clientsMap[ip] = &client{lastSeen: now, count: 1}
		}

		next.ServeHTTP(w, r)
	})
}
