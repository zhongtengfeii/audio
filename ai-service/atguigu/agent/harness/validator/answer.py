def validate_answer(result):
    if not result["text"].strip() or not isinstance(result["cards"], list):
        raise ValueError("无效回复")
    return result
