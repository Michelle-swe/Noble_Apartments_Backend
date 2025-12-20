from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from . import models, schemas
from .database import engine, get_db
from .auth import hash_password, verify_password, create_access_token, get_current_user
import numpy as np
import joblib
import warnings
from dotenv import load_dotenv
load_dotenv()
warnings.filterwarnings('ignore', category=UserWarning)
warnings.filterwarnings('ignore', message='.*sklearn.*')



# Create database tables
models.Base.metadata.create_all(bind=engine)
app = FastAPI(title="Noble Apartments API")



@app.get("/")
def root():
    """API root endpoint"""
    return {
        "message": "Noble Apartments API",
        "version": "1.0.0",
        
    }


# Jwt authentication


@app.post("/user/register", status_code=status.HTTP_201_CREATED)
def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user
    email:  unique
    password: hashed)
    """
    # Check if email already exists
    existing_user = db.query(models.User).filter(
        models.User.email == user_data.email
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user with hashed password
    hashed_password = hash_password(user_data.password)
    new_user = models.User(
        email=user_data.email,
        password=hashed_password,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {
        "message": "User registered successfully",
        "user": {
            "id": new_user.id,
            "email": new_user.email,
            "created_at": new_user.created_at
        }
    }


@app.post("/user/login", response_model=schemas.LoginResponse, status_code=status.HTTP_200_OK)
def login(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    """
    Login and receive JWT token
    JWT token valid for 24 hours
    """
    # Find user
    user = db.query(models.User).filter(
        models.User.email == user_credentials.email
    ).first()
    
    # Verify credentials
    if not user or not verify_password(user_credentials.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Generate JWT token
    access_token = create_access_token(
        data={"user_id": user.id, "email": user.email}
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": user.email
    }




@app.post("/predict-price", response_model=schemas.PricePredictionResponse, status_code=status.HTTP_200_OK)
def predict_price(data: schemas.PricePrediction, 
                  current_user: models.User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """ Predict house price based on features """ 
    model = joblib.load("house_price_prediction.pkl")
    try:
        # Convert input to array for model
        features = np.array([[data.bedrooms, 
                              data.bathrooms,
                              data.toilets,
                              data.parking_space
                              ]])
        price = model.predict(features)[0]
        price = max(0, price) # Ensure non-negative price
        return {"predicted_price": float(price)} 
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Prediction failed: {str(e)}"
        )
    
        



