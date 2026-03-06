//go:build ignore

package main

import (
	"fmt"
	"io"
	"net/http"
)

func main() {
	key := "scr_d20466388165f97dd34a41d20be4"
	postUrl := "https://www.linkedin.com/posts/williamhgates_what-an-unforgettable-experience-visiting-activity-7170133282463285248-tGvT/"
	
	url := fmt.Sprintf("https://v3.scrapetable.com/linkedin/posts?key=%s&postUrl=%s", key, postUrl)
	req, _ := http.NewRequest("GET", url, nil)
	client := &http.Client{}
	resp, err := client.Do(req)
	if err != nil {
		fmt.Println("Error:", err)
		return
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	fmt.Println("Status:", resp.StatusCode)
	fmt.Println("Body:", string(body))
}
