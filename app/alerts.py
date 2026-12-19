ALERT = "alert"
REPEAT = "repeat"
RECOVERED = "recovered"

RECOVERY_MARGIN = 5


class AlertManager:
    def __init__(self, cooldown, required_hits=None):
        self.cooldown = cooldown
        self.required_hits = required_hits or {}
        self.hits = {}
        self.active = {}
        self.muted_until = 0

    def is_muted(self, now):
        return now < self.muted_until

    def mute(self, minutes, now):
        self.muted_until = now + minutes * 60

    def unmute(self):
        self.muted_until = 0

    def evaluate(self, key, value, threshold, now):
        if value >= threshold:
            self.hits[key] = self.hits.get(key, 0) + 1
            if self.hits[key] < self.required_hits.get(key, 1):
                return None
            if key not in self.active:
                self.active[key] = now
                return ALERT
            if now - self.active[key] >= self.cooldown:
                self.active[key] = now
                return REPEAT
            return None
        self.hits[key] = 0
        if key in self.active and value < threshold - RECOVERY_MARGIN:
            del self.active[key]
            return RECOVERED
        return None
