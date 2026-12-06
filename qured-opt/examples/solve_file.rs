//! usage: solve_file <instance.txt> <sa|tabu> <sweeps_or_iters> <restarts> <seed> <threads>
//! Instance format: first line "n m", then m lines "i j v" (x^T Q x triplets, 0-based).
use qured_opt::*;
use std::fs;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 7 {
        eprintln!("usage: solve_file <file> <sa|tabu> <budget> <restarts> <seed> <threads>");
        std::process::exit(2);
    }
    let text = fs::read_to_string(&a[1]).expect("cannot read instance");
    let mut it = text.lines();
    let head: Vec<usize> = it.next().unwrap().split_whitespace().map(|v| v.parse().unwrap()).collect();
    let n = head[0];
    let mut t = Vec::with_capacity(head[1]);
    for l in it {
        let p: Vec<&str> = l.split_whitespace().collect();
        if p.len() == 3 {
            t.push((p[0].parse().unwrap(), p[1].parse().unwrap(), p[2].parse::<f64>().unwrap()));
        }
    }
    let model = Qubo::from_triplets(n, &t).unwrap();
    if a[2] == "temps" {
        let (h, c) = model.temperature_range();
        println!("{{\"hot\":{},\"cold\":{}}}", h, c);
        return;
    }
    let budget: u64 = a[3].parse().unwrap();
    let t_start: Option<f64> = a.get(7).and_then(|v| v.parse().ok());
    let t_end: Option<f64> = a.get(8).and_then(|v| v.parse().ok());
    let restarts: u32 = a[4].parse().unwrap();
    let seed: u64 = a[5].parse().unwrap();
    let threads: usize = a[6].parse().unwrap();
    let s = match a[2].as_str() {
        "sa" => solve_sa(&model, &SaParams { sweeps: budget as u32, restarts, seed, threads, t_start, t_end }),
        "tabu" => solve_tabu(&model, &TabuParams { iterations: budget, restarts, seed, threads, ..Default::default() }),
        _ => panic!("method must be sa or tabu"),
    }
    .unwrap();
    let mean = s.restart_energies.iter().sum::<f64>() / s.restart_energies.len() as f64;
    let bits: String = s.x.iter().map(|&b| if b == 0 { '0' } else { '1' }).collect();
    println!(
        "{{\"method\":\"{}\",\"energy\":{:.9},\"mean\":{:.9},\"seconds\":{:.6},\"hits\":{},\"restarts\":{},\"proposals\":{},\"x\":\"{}\"}}",
        s.method, s.energy, mean, s.seconds, s.restarts_hitting_best, s.restarts, s.proposals, bits
    );
}
