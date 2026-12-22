/* same calls as WRF: init Bcast + Cart_create, then many Gather+Gatherv+Bcast of fields as in restart I/O */
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>
int main(int c,char**v){MPI_Init(&c,&v);int r,n;MPI_Comm_rank(MPI_COMM_WORLD,&r);MPI_Comm_size(MPI_COMM_WORLD,&n);
double T=atof(v[1]),t0=MPI_Wtime();int x[2]={r,1};MPI_Bcast(x,2,MPI_INT,0,MPI_COMM_WORLD);
int d[2]={2,n/2},p[2]={0,0};MPI_Comm cc;MPI_Cart_create(MPI_COMM_WORLD,2,d,p,0,&cc);
if(!r){printf("init ok %.1f\n",MPI_Wtime()-t0);fflush(stdout);}
int N=400000,*cnt=malloc(4*n),*dsp=malloc(4*n);float*a=calloc(N,4),*b=calloc((size_t)N*n,4);long k=0;int go=1;
while(go){int m=(k%3==0)?N:(k%3==1)?1+k%5000:1+k%7;for(int i=0;i<n;i++){cnt[i]=m;dsp[i]=i*m;}
int g[64];MPI_Gather(&m,1,MPI_INT,g,1,MPI_INT,0,cc);MPI_Gatherv(a,m,MPI_FLOAT,b,cnt,dsp,MPI_FLOAT,0,cc);
MPI_Bcast(&m,1,MPI_INT,0,cc);if(k%2)MPI_Scatterv(b,cnt,dsp,MPI_FLOAT,a,m,MPI_FLOAT,0,cc);
if(k%500==0){go=(MPI_Wtime()-t0)<T;MPI_Bcast(&go,1,MPI_INT,0,cc);}k++;}
if(!r)printf("DONE %ld\n",k);MPI_Finalize();}
