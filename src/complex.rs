/// Complex number implementation for SFT computations
/// Following the architecture from the SFT Platform manual

use std::ops::{Add, Sub, Mul, Div, AddAssign, Neg, MulAssign, SubAssign};
use std::fmt;
use serde::{Serialize, Deserialize};
use pyo3::prelude::*;

#[pyclass]
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Complex {
    #[pyo3(get, set)]
    pub re: f64,
    #[pyo3(get, set)]
    pub im: f64,
}

impl Complex {
    /// Create a new complex number
    pub fn new(real: f64, imag: f64) -> Self {
        Complex { re: real, im: imag }
    }
    
    /// Create a real number (imaginary part = 0)
    pub fn real(value: f64) -> Self {
        Complex::new(value, 0.0)
    }
    
    /// Create an imaginary number (real part = 0)
    pub fn imag(value: f64) -> Self {
        Complex::new(0.0, value)
    }
    
    /// Zero complex number
    pub fn zero() -> Self {
        Complex::new(0.0, 0.0)
    }
    
    /// One complex number
    pub fn one() -> Self {
        Complex::new(1.0, 0.0)
    }
    
    /// Calculate the magnitude (absolute value)
    pub fn magnitude(&self) -> f64 {
        (self.re * self.re + self.im * self.im).sqrt()
    }
    
    /// Calculate the squared magnitude
    pub fn magnitude_squared(&self) -> f64 {
        self.re * self.re + self.im * self.im
    }
    
    /// Calculate the complex conjugate
    pub fn conjugate(&self) -> Self {
        Complex::new(self.re, -self.im)
    }
    
    /// Calculate the phase (argument)
    pub fn phase(&self) -> f64 {
        self.im.atan2(self.re)
    }
    
    /// Normalize the complex number
    pub fn normalize(&self) -> Self {
        let mag = self.magnitude();
        if mag == 0.0 {
            *self
        } else {
            Complex::new(self.re / mag, self.im / mag)
        }
    }
    
    /// Create complex number from polar coordinates
    pub fn from_polar(magnitude: f64, phase: f64) -> Self {
        Complex::new(
            magnitude * phase.cos(),
            magnitude * phase.sin()
        )
    }
    
    /// Check if the complex number is approximately zero
    pub fn is_zero(&self, tolerance: f64) -> bool {
        self.magnitude() < tolerance
    }
    
    /// Check if the complex number is real (imaginary part ≈ 0)
    pub fn is_real(&self, tolerance: f64) -> bool {
        self.im.abs() < tolerance
    }
}

#[pymethods]
impl Complex {
    #[new]
    fn py_new(real: f64, imag: f64) -> Self {
        Complex::new(real, imag)
    }

    /// Calculate the magnitude (absolute value)
    #[pyo3(name = "magnitude")]
    fn py_magnitude(&self) -> f64 {
        self.magnitude()
    }

    /// Calculate the phase (argument)
    #[pyo3(name = "phase")]
    fn py_phase(&self) -> f64 {
        self.phase()
    }

    /// Provides a nice string representation in Python, e.g., print(my_complex_num)
    fn __str__(&self) -> String {
        format!("{}", self)
    }

    /// Provides a developer-friendly representation, e.g., in a list
    fn __repr__(&self) -> String {
        format!("Complex(re={}, im={})", self.re, self.im)
    }
}

impl Neg for Complex {
    type Output = Self;

    fn neg(self) -> Self::Output {
        Complex {
            re: -self.re,
            im: -self.im,
        }
    }
}

impl Add for Complex {
    type Output = Self;
    
    fn add(self, other: Self) -> Self {
        Complex::new(self.re + other.re, self.im + other.im)
    }
}

impl Sub for Complex {
    type Output = Self;
    
    fn sub(self, other: Self) -> Self {
        Complex::new(self.re - other.re, self.im - other.im)
    }
}

impl SubAssign for Complex {
    fn sub_assign(&mut self, other: Self) {
        self.re -= other.re;
        self.im -= other.im;
    }
}


impl Mul for Complex {
    type Output = Self;
    
    fn mul(self, other: Self) -> Self {
        Complex::new(
            self.re * other.re - self.im * other.im,
            self.re * other.im + self.im * other.re
        )
    }
}

impl Mul<f64> for Complex {
    type Output = Self;
    
    fn mul(self, scalar: f64) -> Self {
        Complex::new(self.re * scalar, self.im * scalar)
    }
}

impl Div for Complex {
    type Output = Self;
    
    fn div(self, other: Self) -> Self {
        let denominator = other.magnitude_squared();
        if denominator == 0.0 {
            panic!("Division by zero complex number");
        }
        
        let numerator = self * other.conjugate();
        Complex::new(numerator.re / denominator, numerator.im / denominator)
    }
}

impl Div<f64> for Complex {
    type Output = Self;
    
    fn div(self, scalar: f64) -> Self {
        if scalar == 0.0 {
            panic!("Division by zero");
        }
        Complex::new(self.re / scalar, self.im / scalar)
    }
}

impl AddAssign for Complex {
    fn add_assign(&mut self, other: Self) {
        self.re += other.re;
        self.im += other.im;
    }
}

impl MulAssign for Complex {
    fn mul_assign(&mut self, other: Self) {
        let old_re = self.re;
        // (a + bi) * (c + di) = (ac - bd) + (ad + bc)i
        self.re = self.re * other.re - self.im * other.im;
        self.im = old_re * other.im + self.im * other.re;
    }
}


impl fmt::Display for Complex {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.im >= 0.0 {
            write!(f, "{:.4} + {:.4}i", self.re, self.im)
        } else {
            write!(f, "{:.4} - {:.4}i", self.re, -self.im)
        }
    }
}

impl From<f64> for Complex {
    fn from(value: f64) -> Self {
        Complex::real(value)
    }
}

impl From<(f64, f64)> for Complex {
    fn from((real, imag): (f64, f64)) -> Self {
        Complex::new(real, imag)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    
    #[test]
    fn test_basic_operations() {
        let a = Complex::new(3.0, 4.0);
        let b = Complex::new(1.0, 2.0);
        
        assert_eq!(a + b, Complex::new(4.0, 6.0));
        assert_eq!(a - b, Complex::new(2.0, 2.0));
        assert_eq!(a.magnitude(), 5.0);
        assert_eq!(a.conjugate(), Complex::new(3.0, -4.0));
    }
    
    #[test]
    fn test_multiplication() {
        let a = Complex::new(2.0, 3.0);
        let b = Complex::new(4.0, -1.0);
        let result = a * b;
        
        assert_eq!(result, Complex::new(11.0, 10.0));
    }
    
    #[test]
    fn test_polar_conversion() {
        let c = Complex::from_polar(5.0, std::f64::consts::PI / 4.0);
        let expected_real = 5.0 * (std::f64::consts::PI / 4.0).cos();
        let expected_imag = 5.0 * (std::f64::consts::PI / 4.0).sin();
        
        assert!((c.real - expected_real).abs() < 1e-10);
        assert!((c.imag - expected_imag).abs() < 1e-10);
    }
}