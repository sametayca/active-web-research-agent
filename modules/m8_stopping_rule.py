class StoppingRuleM8:
    """
    M8: Bilgi Kazancı ve Durma Kuralı
    Yeni arama turunda bağımsız küme kazancı (Delta_k) sıfırsa veya arama bütçesi (maksimum tur/sayfa)
    dolmuşsa döngüyü sonlandırır.
    """
    def __init__(self, max_turns: int = 3, min_gain: int = 1):
        self.max_turns = max_turns
        self.min_gain = min_gain

    def should_stop(self, current_turn: int, previous_k: int, current_k: int) -> bool:
        if current_turn >= self.max_turns:
            return True
        delta_k = current_k - previous_k
        if current_turn > 1 and delta_k < self.min_gain:
            return True
        return False
