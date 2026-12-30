// The meeting rooms of an office: a small server that keeps everything in one JSON file. Only the standard library.
//
//	go build -o roomdesk . && PORT=8080 ROOMS_FILE=rooms.json ./roomdesk
//
// Who asks stands in the header X-User: the login in front of this server puts it there. ../README.md has the whole agreement.
package main

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"os"
	"slices"
	"strconv"
	"sync"
	"time"
	_ "time/tzdata"
)

const moment = "2006-01-02T15:04"

var brussels, _ = time.LoadLocation("Europe/Brussels")

type Rules struct {
	Keepers     []string `json:"keepers"`
	Opens       string   `json:"opens"`
	Closes      string   `json:"closes"`
	Longest     int      `json:"longest"`   // minutes
	DaysAhead   int      `json:"daysAhead"` // how early one may book
	PerPerson   int      `json:"perPerson"`
	LateMinutes int      `json:"lateMinutes"`
}
type Room struct {
	Code  string `json:"code"`
	Name  string `json:"name"`
	Seats int    `json:"seats"`
}
type Booking struct {
	Nr        int    `json:"nr"`
	Room      string `json:"room"`
	By        string `json:"by"`
	From      string `json:"from"`
	To        string `json:"to"`
	People    int    `json:"people"`
	Cancelled bool   `json:"cancelled"`
}

// Mail is what still has to be sent; another program does that and empties the list.
type Mail struct {
	About   string `json:"about"` // room, booked, cancelled
	Room    string `json:"room,omitempty"`
	Booking int    `json:"booking,omitempty"`
	By      string `json:"by"`
	Late    bool   `json:"late,omitempty"`
}
type Office struct {
	Rules    Rules     `json:"rules"`
	Rooms    []Room    `json:"rooms"`
	Bookings []Booking `json:"bookings"`
	Mails    []Mail    `json:"mails"`
}

// No is a refusal: a status and the reason in words.
type No struct {
	Status int
	Why    string
}

func (n No) Error() string { return n.Why }

func (o *Office) isKeeper(who string) bool { return slices.Contains(o.Rules.Keepers, who) }

func (o *Office) room(code string) *Room {
	for i := range o.Rooms {
		if o.Rooms[i].Code == code {
			return &o.Rooms[i]
		}
	}
	return nil
}

func at(s string) time.Time {
	t, _ := time.ParseInLocation(moment, s, brussels)
	return t
}

func (o *Office) addRoom(who string, r Room) error {
	switch {
	case !o.isKeeper(who):
		return No{403, "only a keeper does this"}
	case o.room(r.Code) != nil:
		return No{409, "that room is there already"}
	case r.Seats < 1:
		return No{422, "a room has a seat at least"}
	}
	o.Rooms = append(o.Rooms, r)
	o.Mails = append(o.Mails, Mail{About: "room", Room: r.Code, By: who})
	return nil
}

func (o *Office) book(who string, b Booking, now time.Time) (int, error) {
	from, errFrom := time.ParseInLocation(moment, b.From, brussels)
	to, errTo := time.ParseInLocation(moment, b.To, brussels)
	room := o.room(b.Room)
	switch {
	case errFrom != nil || errTo != nil:
		return 0, No{400, "that is no time"}
	case room == nil:
		return 0, No{404, "no such room"}
	case from.Minute()%15 != 0 || to.Minute()%15 != 0:
		return 0, No{422, "on the quarter of an hour, please"}
	case !to.After(from):
		return 0, No{422, "it ends before it starts"}
	case from.Weekday() == time.Saturday || from.Weekday() == time.Sunday, b.From[11:] < o.Rules.Opens, b.From[:10] != b.To[:10], b.To[11:] > o.Rules.Closes:
		return 0, No{422, "the office is closed then"}
	case to.Sub(from) > time.Duration(o.Rules.Longest)*time.Minute:
		return 0, No{422, "that is too long"}
	case from.Before(now):
		return 0, No{422, "that is over"}
	case b.From[:10] > now.AddDate(0, 0, o.Rules.DaysAhead).Format(time.DateOnly):
		return 0, No{422, "that is too far away"}
	case b.People < 1:
		return 0, No{422, "for how many?"}
	case b.People > room.Seats:
		return 0, No{422, "not enough seats"}
	}
	last, mine := 0, 0
	for _, x := range o.Bookings {
		last = max(last, x.Nr)
		if x.Cancelled {
			continue
		}
		if x.Room == b.Room && at(x.From).Before(to) && from.Before(at(x.To)) {
			return 0, No{409, "the room is taken"}
		}
		if x.By == who && at(x.To).After(now) {
			mine++
		}
	}
	if !o.isKeeper(who) && mine >= o.Rules.PerPerson {
		return 0, No{409, "you have enough bookings"}
	}
	b.Nr, b.By, b.Cancelled = last+1, who, false
	o.Bookings = append(o.Bookings, b)
	o.Mails = append(o.Mails, Mail{About: "booked", Booking: b.Nr, By: who})
	return b.Nr, nil
}

func (o *Office) cancel(who string, nr int, now time.Time) error {
	i := slices.IndexFunc(o.Bookings, func(b Booking) bool { return b.Nr == nr })
	if i < 0 {
		return No{404, "no such booking"}
	}
	b := &o.Bookings[i]
	switch {
	case b.By != who && !o.isKeeper(who):
		return No{403, "that is not yours"}
	case b.Cancelled:
		return No{409, "it is off already"}
	case !at(b.From).After(now):
		return No{409, "it has started"}
	}
	b.Cancelled = true
	late := at(b.From).Sub(now) <= time.Duration(o.Rules.LateMinutes)*time.Minute
	o.Mails = append(o.Mails, Mail{About: "cancelled", Booking: nr, By: who, Late: late})
	return nil
}

// Server reads the file for every question and writes it back as a whole, one question at a time.
type Server struct {
	sync.Mutex
	file      string
	testClock bool // then a test says what time it is, in the header X-Clock
}

func (s *Server) handle(status int, do func(o *Office, r *http.Request, who string, now time.Time) (any, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s.Lock()
		defer s.Unlock()
		out, err := s.answer(r, do)
		var no No
		if errors.As(err, &no) {
			status, out := no.Status, map[string]string{"error": no.Why}
			w.WriteHeader(status)
			json.NewEncoder(w).Encode(out)
			return
		}
		if err != nil {
			log.Print(err)
			http.Error(w, `{"error":"something broke here"}`, 500)
			return
		}
		w.WriteHeader(status)
		json.NewEncoder(w).Encode(out)
	}
}

func (s *Server) answer(r *http.Request, do func(o *Office, r *http.Request, who string, now time.Time) (any, error)) (any, error) {
	who, now := r.Header.Get("X-User"), time.Now().In(brussels)
	if who == "" {
		return nil, No{401, "who are you?"}
	}
	if s.testClock {
		now = at(r.Header.Get("X-Clock"))
	}
	text, err := os.ReadFile(s.file)
	if err != nil {
		return nil, err
	}
	var o Office
	if err := json.Unmarshal(text, &o); err != nil {
		return nil, err
	}
	out, err := do(&o, r, who, now)
	if err != nil || r.Method == http.MethodGet {
		return out, err
	}
	if text, err = json.MarshalIndent(o, "", " "); err != nil {
		return nil, err
	}
	if err := os.WriteFile(s.file+".new", text, 0o600); err != nil {
		return nil, err
	}
	return out, os.Rename(s.file+".new", s.file)
}

func read[T any](r *http.Request) (T, error) {
	var x T
	if err := json.NewDecoder(r.Body).Decode(&x); err != nil {
		return x, No{400, "that is not understood"}
	}
	return x, nil
}

func main() {
	s := &Server{file: os.Getenv("ROOMS_FILE"), testClock: os.Getenv("TEST_CLOCK") == "1"}
	http.HandleFunc("POST /rooms", s.handle(201, func(o *Office, r *http.Request, who string, _ time.Time) (any, error) {
		room, err := read[Room](r)
		if err != nil {
			return nil, err
		}
		return room, o.addRoom(who, room)
	}))
	http.HandleFunc("POST /bookings", s.handle(201, func(o *Office, r *http.Request, who string, now time.Time) (any, error) {
		b, err := read[Booking](r)
		if err != nil {
			return nil, err
		}
		nr, err := o.book(who, b, now)
		return map[string]int{"nr": nr}, err
	}))
	http.HandleFunc("POST /bookings/{nr}/cancel", s.handle(200, func(o *Office, r *http.Request, who string, now time.Time) (any, error) {
		nr, _ := strconv.Atoi(r.PathValue("nr"))
		return map[string]int{"nr": nr}, o.cancel(who, nr, now)
	}))
	http.HandleFunc("GET /rooms/{code}/{day}", s.handle(200, func(o *Office, r *http.Request, _ string, _ time.Time) (any, error) {
		out := []Booking{}
		for _, b := range o.Bookings {
			if b.Room == r.PathValue("code") && !b.Cancelled && b.From[:10] == r.PathValue("day") {
				out = append(out, b)
			}
		}
		slices.SortFunc(out, func(a, b Booking) int { return at(a.From).Compare(at(b.From)) })
		return out, nil
	}))
	log.Fatal(http.ListenAndServe("127.0.0.1:"+os.Getenv("PORT"), nil))
}
