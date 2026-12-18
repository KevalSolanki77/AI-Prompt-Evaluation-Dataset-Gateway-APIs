class APIException(Exception):
    def __init__(
        self, 
        title:str, 
        status_code:int, 
        detail:str, 
        type: str = 'about:blank'
    ):
        super().__init__(detail)
        self.type = type
        self.title = title
        self.status_code = status_code
        self.detail = detail