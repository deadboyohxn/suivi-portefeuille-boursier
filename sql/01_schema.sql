DROP TABLE IF EXISTS transactions CASCADE ;
DROP TABLE IF EXISTS prix_journaliers CASCADE ;
DROP TABLE IF EXISTS instruments CASCADE ;

CREATE TABLE instruments (
    instrument_id bigint GENERATED ALWAYS AS IDENTITY,  
    ticker text NOT NULL UNIQUE  ,
    nom text  NOT NULL ,
    type_instrument text CHECK(type_instrument IN ( 'action' , 'indice')) NOT NULL  ,
    secteur text  ,
    place text , 
    devise CHAR(3) NOT NULL ,
    indice_de_ref_id bigint ,
    PRIMARY KEY (instrument_id) ,
    FOREIGN KEY (indice_de_ref_id) REFERENCES instruments(instrument_id)
) ;


CREATE TABLE prix_journaliers (
    instrument_id bigint NOT NULL ,
    date_cours DATE NOT NULL ,
    ouverture NUMERIC(12,4) ,
    plus_haut NUMERIC(12,4) ,
    plus_bas NUMERIC(12,4) ,
    cloture NUMERIC(12,4) NOT NULL CHECK (cloture > 0) ,
    volume bigint ,
    PRIMARY KEY (instrument_id , date_cours) ,
    CHECK (plus_haut >= plus_bas),
    FOREIGN KEY (instrument_id) REFERENCES  instruments(instrument_id)


) ; 


CREATE TABLE transactions ( 
    transaction_id bigint  GENERATED ALWAYS AS IDENTITY  ,
    instrument_id bigint NOT NULL,
    date_achat date  NOT NULL ,
    quantite integer NOT NULL CHECK (quantite > 0) ,
    prix_achat NUMERIC(12,4) NOT NULL CHECK ( prix_achat > 0) ,
    PRIMARY KEY (transaction_id) ,
    FOREIGN KEY (instrument_id) REFERENCES instruments(instrument_id)
) ;