"""Application layer: classification, alert priorities and simulated response."""


def classify(contact) -> str:
    """Classify simulated contacts from their synthetic rotor/RF attributes."""
    return "drone" if contact.rotor_hz > 40 and contact.rf_link else "bird"


def classify_priority(classification: str, distance: float, safe_radius: float) -> str:
    if classification == "drone" and distance <= safe_radius:
        return "HIGH"
    if classification == "drone" and distance <= safe_radius * 1.4:
        return "MEDIUM"
    return "LOW"


class Kalkan:
    def __init__(self, radar, db, user: str = "system"):
        self.radar = radar
        self.db = db
        self.user = user
        self.safe_radius = 500
        self.auto_jam = False
        self.alerted = set()
        self.seen = set()
        self.latest_spectrum = [-92.0] * 48
        self.waterfall_history = []
        self.last_events = []

    def tick(self, dt: float = 0.5):
        contacts = self.radar.step(dt)
        self.latest_spectrum = self.radar.generate_spectrum(contacts, bins=48)
        if self.radar.running:
            self.waterfall_history.insert(0, list(self.latest_spectrum))
            if len(self.waterfall_history) > 40:
                self.waterfall_history.pop()
        new, current_events = [], []
        for c in contacts:
            cat = classify(c)
            priority = classify_priority(cat, c.distance, self.safe_radius)
            event = self.radar.make_signal_event(c, self.latest_spectrum)
            current_events.append((event, cat, priority))
            if c.id not in self.seen:
                self.seen.add(c.id)
                self.db.record_detection(c.id, cat, c.distance)
                self.db.record_signal(event, cat)
                if cat == "bird":
                    self.db.add_notification(event.event_id, "LOW", cat,
                        f"Bird #{c.id} detected at {c.distance:.0f} m (rotor {c.rotor_hz:.1f} Hz)")
                elif priority == "MEDIUM":
                    self.db.add_notification(event.event_id, "MEDIUM", cat,
                        f"Approaching drone #{c.id} at {c.distance:.0f} m")
            if cat == "drone" and c.distance <= self.safe_radius and c.id not in self.alerted:
                self.alerted.add(c.id)
                new.append(c)
                self.db.record_alert(c.id, c.distance, "alert")
                self.db.record_signal(event, cat)
                message = f"ALERT drone #{c.id} inside safe zone at {c.distance:.0f} m"
                self.db.log(self.user, message)
                self.db.add_notification(event.event_id, "HIGH", cat, message)
                if self.auto_jam:
                    self.jam(c.id)
        self.last_events = current_events
        return contacts, new

    def jam(self, contact_id: int) -> bool:
        """Simulation only: change an in-memory flag; transmit nothing."""
        for c in self.radar.contacts:
            if c.id == contact_id and classify(c) == "drone" and c.distance <= self.safe_radius and not c.jammed:
                c.jammed = True
                self.db.record_alert(c.id, c.distance, "jam")
                message = f"JAM (simulated) drone #{c.id}"
                self.db.log(self.user, message)
                self.db.add_notification(f"JAM-{c.id}", "HIGH", "countermeasure", message)
                return True
        return False
