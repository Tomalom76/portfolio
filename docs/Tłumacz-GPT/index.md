### TŁUMACZ - GPT

# Opis:

    W tym projekcie starałem się stworzyć chatGPT, z którym nie będę rozmawiać poprzez stronę www tylko bezpośrednio,
    za pomocą API z platformą OpenAI. Dlatego nie przerwie mi nagle rozmowy z uwagi na brak tokenów free (mam na myśli darmowe
    konto chataGPT). Korzysta on z opłat, ale tylko z tej ilości jaką sami sobie przelejemy na platformę OpenAI.

    Drugi zamysły, bardziej ambitny, to stworzenie chatu głosowego, z którym będę mógł rozmawiać w czasie rzeczywistym.
    Główny zamiar był taki by zrobić z niego tłumacza na bierząco, dlatego w tytule jest Tłumacz, ale można z nim rozmawiać
    głosowo, za pośrednictwem mikrofonu, na każdy dowolny temat, także w obcym języku. 

# Sprawy Techniczne:

    Z punktu wiedzenia technicznego, chatGPT jest osadzony na modelu 6-Luna, 
    ale można go z poziomu kodu przełączać na bardziej ambitne modele takie 
    jak np.Astra . Jednak podłączyć można swobodnie każdy model, aktualnie 
    obsługiwany przez platformę OpenAI.
    W program wbudowałem domyślnie trzy modele typu 6, razem z cennikami, 
    gdyż program na bierząco liczy ile pieniędzy wydaliśmy na konwersację. 
    Program posiada także pamięć i zapamiętuje rozmowy zupełnie podobnie do 
    tego co robi chatGPT na stronie www. Ma również dostęp do internetu i 
    może być na bierząco z wieloma tematami rozmów.


<figure markdown="1">
  <img src="https://raw.githubusercontent.com/Tomalom76/portfolio/main/docs/Tłumacz-GPT/images/pelen1.jpg" alt="Przykład chatu GPT" width="600">
  <figcaption>Przykład chatu GPT</figcaption>
</figure>

    Model głosowy opiera się na modelu *gpt-realtime-2.1-mini* i można go 
    swobodnie przełączyć na jego wersję pełną *gpt-realtime-2.1*, jednak 
    jest ona znacznie droższa. Mimo wszystko mniejszy model spokojnie daje
    sobie radę z rozmową w czasie rzeczywistym na dowolny temat oraz
    z tłumaczeniem. 
    W programie przejść można go uruchomić przesuwając suwak znajdujący się
    w lewej, górnej części ekranu. Jest także dodany osobny licznik, 
    ile do tej pory wydaliśmy. Oprócz tego, że jest w zakładce po lewej 
    stronie ekranu, to jest także w listwie dolnej na panelu konwersacji, 
    liczony w dolarach. Nie są to zbyt duże koszty i za przykładowe 5 dolarów, 
    można rozmawiać bardzo długo. Niestety w przypadku modelu droższego, 
    koszt rozmów znacznie wzrasta. 

<figure markdown="1">
  <img src="https://raw.githubusercontent.com/Tomalom76/portfolio/main/docs/Tłumacz-GPT/images/pelen2.jpg" alt="Przykład chatu głosowego" width="600">
  <figcaption>Przykład chatu głosowego</figcaption>
</figure>

